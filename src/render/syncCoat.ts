// Keeps the dog's colours the same as the project's coat, and is the brush: it composes base, pattern and paint
// with the engine (composeCoat.ts, the function the export calls), hands the colours to the scene, and while the
// Paint tool is on turns presses on the dog into dabs on the paint layer.
// No Babylon import here: it talks to the scene only through the Viewport.
//
// Trap: pattern and paint live on the DETAIL mesh's vertices. While only the preview LOD is on show (the first
// seconds, or a detail mesh that failed to load) the dog wears its base colour alone and cannot be painted.
import type { MeshData } from '../contracts/meshData';
import { applyDab, beginStroke, buildAdjacency, cancelStroke, collectDab, hasStrokeChanged, type Adjacency, type Stroke } from '../engine/colour/brush';
import { castRay } from '../engine/colour/castRay';
import { composeUnderPaint, layPaint } from '../engine/colour/composeCoat';
import { hexToLinear, linearToHex, mixCoatColours, readCoatMasks, type CoatMasks } from '../engine/colour/mixCoatColour';
import { packPaint, unpackPaint, type PaintLayer } from '../engine/colour/paintLayer';
import { buildPointGrid, findNearest, type PointGrid } from '../engine/colour/pointGrid';
import { applyPhotoPaint, placePhoto, projectPhoto } from '../engine/colour/photoProjection';
import { makeStencilMesh, type StencilMesh } from '../engine/colour/stencil';
import { commitPaint, notePainted, setBrush, usePaint } from '../state/paintStore';
import { loadPhoto } from '../state/photoPixels';
import { setPaint, useProject } from '../state/projectStore';
import { useSession } from '../state/sessionStore';
import type { PointerTool } from './pointerTool';
import type { Viewport } from './renderScene';

type Vec3 = [number, number, number];

/** The mesh on show, as the coat needs it. `topologyRevision` null: the preview LOD, which holds no pattern or paint. */
export interface ShownMesh { mesh: MeshData; topologyRevision: string | null }

export interface CoatSync {
  /** Call when another mesh is on show (a breed, or its detail mesh arriving): recolours it. */
  setMesh(shown: ShownMesh): void;
  /** Call with the posed, fitted positions of the mesh on show and the triangles drawn of it, whenever either changes: the brush hits these. */
  setPosed(positions: Float32Array, indices: Uint32Array): void;
  /** The colours on show, r, g, b per vertex (linear light), or null before a dog is coloured. Not a copy: do not write to it. */
  colours(): Float32Array | null;
  stop(): void;
}

/** A bucket for "which vertex is nearest": about two edges of a 50 000-vertex dog, metres. */
const NEAREST_CELL_M = 0.01;

/** `onRecoloured` is told when the coat on show has changed as a whole (not for each dab of a stroke in progress). */
export function startCoatSync(viewport: Viewport, onRecoloured: () => void): CoatSync {
  // Everything worked out once per detail mesh, and the coat as last composed on it.
  let coat: {
    mesh: MeshData;
    topologyRevision: string;
    masks: CoatMasks;
    stencilMesh: StencilMesh;
    /** Base, belly and pattern per vertex, before paint. */
    under: Float32Array;
    /** The paint, r g b a per vertex, as the project holds it or as a stroke in progress has it. */
    dense: Uint8Array;
    /** The project's layer `dense` was made from (or was packed into). */
    layer: PaintLayer | null;
    final: Float32Array;
    // Made by the first stroke: a dog that is never painted never pays for them.
    edges?: Adjacency;
    grid?: PointGrid;
  } | null = null;
  let posed: { positions: Float32Array; indices: Uint32Array } | null = null;
  let plainRgb: Float32Array | null = null;

  const recolour = (underChanged: boolean) => {
    if (!coat) return;
    const { colour } = useProject.getState();
    if (underChanged) coat.under = composeUnderPaint(coat.masks, coat.stencilMesh, colour);
    if (colour.paint !== coat.layer) {
      const { dense, moved } = unpackPaint(colour.paint, coat.mesh.positions, coat.topologyRevision);
      coat.dense = dense;
      coat.layer = colour.paint;
      if (moved) {
        // Painted on another model of this breed: it has just been carried over by nearest point. Keep it as
        // this model's paint from here on, and tell the person (the Paint panel shows `moved`).
        coat.layer = packPaint(dense, coat.mesh.positions, coat.topologyRevision);
        setPaint(coat.layer);
        usePaint.setState({ moved: true });
      }
    }
    layPaint(coat.under, coat.masks.dark, coat.dense, coat.final);
    viewport.paintDog(coat.final);
    onRecoloured();
  };

  // ---- the brush ----

  let stroke: Stroke | null = null;
  let lastRest: Vec3 | null = null;

  /** One dab at a rest-space point, and its mirror if symmetry is on. `seeds`: the hit triangle's corners, or none to start from the nearest vertex. */
  const dabAt = (rest: Vec3, seeds: number[] | null) => {
    if (!coat || !stroke) return;
    const { positions } = coat.mesh;
    const { sizeCm, softness, symmetry } = usePaint.getState();
    const radiusM = sizeCm / 100;
    const edges = (coat.edges ??= buildAdjacency(coat.mesh.indices, positions.length / 3));
    const grid = (coat.grid ??= buildPointGrid(positions, NEAREST_CELL_M));
    const changed: number[] = [];
    const places: [Vec3, number[] | null][] = [[rest, seeds]];
    if (symmetry) places.push([[-rest[0], rest[1], rest[2]], null]);
    for (const [centre, given] of places) {
      // A place with no vertex within reach is off the dog (the mirror of a one-sided mesh, a gap a fast drag crossed).
      const nearest = given ? -1 : findNearest(grid, centre[0], centre[1], centre[2], Math.max(radiusM, NEAREST_CELL_M * 2));
      const from = given ?? (nearest >= 0 ? [nearest] : []);
      if (from.length) changed.push(...applyDab(coat.dense, stroke, collectDab(positions, edges, from, centre, radiusM, softness)));
    }
    if (!changed.length) return;
    layPaint(coat.under, coat.masks.dark, coat.dense, coat.final, changed);
    viewport.paintDog(coat.final, changed);
  };

  /** Where a ray meets the posed dog, as the triangle's corners and the same point on the REST mesh. */
  const hitAt = (origin: Vec3, direction: Vec3): { corners: number[]; rest: Vec3; nearest: number } | null => {
    if (!coat || !posed) return null;
    const hit = castRay(posed.positions, posed.indices, origin, direction);
    if (!hit) return null;
    const corners = Array.from(posed.indices.subarray(hit.triangle * 3, hit.triangle * 3 + 3));
    const rest = [0, 1, 2].map((axis) => corners.reduce((sum, vertex, k) => sum + coat!.mesh.positions[vertex * 3 + axis] * hit.weights[k], 0)) as Vec3;
    return { corners, rest, nearest: corners[hit.weights.indexOf(Math.max(...hit.weights))] };
  };

  const brush: PointerTool = {
    begin(origin, direction) {
      const hit = hitAt(origin, direction);
      if (!hit || !coat) return false;
      const { tool, colour } = usePaint.getState();
      if (tool === 'pick') {
        // The colour the dog wears there, as composed: what is seen is what is picked. Then back to the brush.
        const at = hit.nearest * 3;
        setBrush({ colour: linearToHex(coat.final[at], coat.final[at + 1], coat.final[at + 2]), tool: 'brush' });
        return true;
      }
      stroke = beginStroke(tool === 'eraser' ? null : hexToLinear(colour));
      dabAt(hit.rest, hit.corners);
      lastRest = hit.rest;
      return true;
    },
    move(origin, direction) {
      const hit = stroke && hitAt(origin, direction);
      if (!hit) return;
      // A fast drag lands far from the last dab: fill the way between with dabs half a radius apart, each
      // started from the vertex nearest it. Across a gap in the dog (leg to leg) those find nothing and are skipped.
      const from = lastRest ?? hit.rest;
      const gap = Math.hypot(hit.rest[0] - from[0], hit.rest[1] - from[1], hit.rest[2] - from[2]);
      const steps = Math.min(64, Math.floor(gap / Math.max(0.002, usePaint.getState().sizeCm / 200)));
      for (let step = 1; step < steps; step++) dabAt(from.map((value, axis) => value + ((hit.rest[axis] - value) * step) / steps) as Vec3, null);
      dabAt(hit.rest, hit.corners);
      lastRest = hit.rest;
    },
    end() {
      if (!coat || !stroke) return;
      const changed = hasStrokeChanged(coat.dense, stroke);
      const painted = stroke.colour !== null;
      stroke = null;
      lastRest = null;
      if (!changed) return;
      // One stroke is one command (spec §08A): the project gets the whole layer after it, Undo the one before.
      coat.layer = packPaint(coat.dense, coat.mesh.positions, coat.topologyRevision);
      commitPaint(coat.layer);
      if (painted) notePainted();
    },
    probe(origin, direction) {
      const hit = coat && posed && castRay(posed.positions, posed.indices, origin, direction);
      return hit ? (origin.map((value, axis) => value + direction[axis] * hit.distance) as Vec3) : null;
    },
    cancel() {
      if (!coat || !stroke) return;
      const restored = cancelStroke(coat.dense, stroke);
      stroke = null;
      lastRest = null;
      layPaint(coat.under, coat.masks.dark, coat.dense, coat.final, restored);
      viewport.paintDog(coat.final, restored);
    },
  };

  /**
   * "Project colours": paints the dog from the owner's photo on show, as the camera sees both now. One Undo
   * step, like a stroke. Only the vertices the photo covers, that face the camera and are not hidden take
   * colour (engine/colour/photoProjection.ts); the owner fixes the rest by brush.
   */
  const projectFromPhoto = async () => {
    const view = useSession.getState().photoView;
    const photo = view && useProject.getState().photos[view];
    if (!view || !photo || !coat || !posed) return;
    const { pixels } = await loadPhoto(photo.dataUrl);
    const [onto, shape] = [coat, posed];
    if (onto !== coat || !shape) return; // another mesh came on show while the photo was read
    const { camera, middleM } = viewport.getView();
    const changed = applyPhotoPaint(onto.dense, projectPhoto(shape, camera, placePhoto(camera, view, middleM, photo.place, photo.aspect), pixels, photo.balance));
    if (!changed.length) return;
    onto.layer = packPaint(onto.dense, onto.mesh.positions, onto.topologyRevision);
    commitPaint(onto.layer);
  };

  // The brush has the pointer only in the Paint mode, with Paint (not Look) chosen, on a mesh that can hold paint.
  let brushOn = false;
  const giveBrush = () => {
    const on = coat !== null && useSession.getState().stage === 'colour.paint' && useSession.getState().dialog === null && !usePaint.getState().look;
    if (on === brushOn) return;
    brushOn = on;
    viewport.setPointerTool(on ? brush : null);
  };

  const stops = [
    useProject.subscribe((project, before) => {
      const [now, was] = [project.colour, before.colour];
      if (now === was) return;
      if (!coat) return showPlain();
      recolour(now.baseHex !== was.baseHex || now.lightness !== was.lightness || now.lighterBelly !== was.lighterBelly || now.pattern !== was.pattern);
    }),
    useSession.subscribe((session, before) => {
      giveBrush();
      if (session.projectAsk && session.projectAsk !== before.projectAsk) void projectFromPhoto();
    }),
    usePaint.subscribe(giveBrush),
  ];

  let plain: MeshData | null = null;
  /** The preview LOD: base colour and belly only. */
  const showPlain = () => {
    if (!plain?.colours) return;
    plainRgb = mixCoatColours(plain.colours, useProject.getState().colour);
    viewport.paintDog(plainRgb);
    onRecoloured();
  };

  return {
    setMesh({ mesh, topologyRevision }) {
      stroke = null;
      if (topologyRevision === null) {
        coat = null;
        plain = mesh;
        plainRgb = null;
        showPlain();
      } else {
        const count = mesh.positions.length / 3;
        coat = { mesh, topologyRevision, masks: readCoatMasks(mesh.colours, count), stencilMesh: makeStencilMesh(mesh), under: new Float32Array(0), dense: new Uint8Array(count * 4), layer: null, final: new Float32Array(count * 3) };
        recolour(true);
      }
      giveBrush();
    },
    setPosed(positions, indices) {
      posed = { positions, indices };
    },
    colours: () => (coat ? coat.final : plainRgb),
    stop() {
      for (const stop of stops) stop();
      viewport.setPointerTool(null);
    },
  };
}

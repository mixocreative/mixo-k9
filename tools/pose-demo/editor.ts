// Pose editor for the demo page: click a bone dot, turn it with the rotate rings, save the pose to a JSON file that
// Claude reads back into blender/export_pose_demo.py (owner, 2026-12-17: "let me edit pose and save it so u know").
// Saved file: tools/pose-demo/saved/<name>.json, written by the dev server (vite.config.ts savePoses).
import {
  Color3, GizmoManager, Matrix, MeshBuilder, Quaternion, StandardMaterial, Vector3, type Mesh, type Scene, type Skeleton, type TransformNode,
} from '@babylonjs/core';

const DOT_MM = 7;   // dot size; the dachshund is ~600 mm long, so this stays clickable without hiding the body

export interface PoseEditor {
  setEnabled(on: boolean): void;
  /** Writes every bone's posed and rest world matrix; `from` names the pose and face it started from. */
  save(name: string, from: string): Promise<string>;
  resetSelected(): void;
  /** Gives the picked bone's .L/.R twin the same turn, mirrored left-right; false when the bone has no twin. */
  mirrorSelected(): boolean;
  /** Puts back the bone turned by the last drag or reset; false when there is nothing left to undo. */
  undo(): boolean;
  /** Forgets the undo history: a pose button rebuilds the skeleton, so old steps would land on the wrong pose. */
  clearHistory(): void;
  /** Bones the owner can pick, in skeleton order (helper bones included). */
  readonly bones: string[];
  /** Picks a bone by name, as clicking its dot does; '' picks nothing. */
  select(bone: string): void;
}

/** Builds the editor over a loaded skeleton. Side effects: adds hidden dots and a gizmo to the scene. */
export function createPoseEditor(scene: Scene, skeleton: Skeleton, onSelect: (bone: string) => void): PoseEditor {
  const gizmos = new GizmoManager(scene);
  gizmos.positionGizmoEnabled = false;
  gizmos.rotationGizmoEnabled = true;
  gizmos.usePointerToAttachGizmos = false;   // TRAP: on by default it attaches to the dog mesh on any click
  if (gizmos.gizmos.rotationGizmo) gizmos.gizmos.rotationGizmo.updateGizmoRotationToMatchAttachedMesh = true;
  gizmos.attachToNode(null);

  const mat = new StandardMaterial('bone-dot', scene);
  mat.emissiveColor = new Color3(1, 0.55, 0.1);
  mat.disableLighting = true;
  const picked = new StandardMaterial('bone-dot-picked', scene);
  picked.emissiveColor = new Color3(0.2, 0.9, 1);
  picked.disableLighting = true;
  const dots = new Map<string, Mesh>();
  const nodeOf = new Map<string, TransformNode>();
  for (const bone of skeleton.bones) {
    const node = bone.getTransformNode();
    if (!node) continue;
    nodeOf.set(bone.name, node);
    // helpers (breast.*, haunch.*) get dots too: the owner wants to set them by hand (2026-12-17). Their dots sit
    // mid-bone like the rest, clear of the thigh and arm dots that hid behind them when dots sat on the joints.
    const dot = MeshBuilder.CreateSphere(`dot:${bone.name}`, { diameter: 1 }, scene);
    dot.parent = node;
    // TRAP: at the joint, the thigh, pelvis, haunch and tail-root dots sat on one spot and the click took whichever
    // was in front; halfway to the first child puts each dot on its own bone. A last bone keeps its joint dot.
    const child = bone.getChildren().map((c) => c.getTransformNode()).find((n) => n);
    if (child) dot.position.copyFrom(child.position.scale(0.5));
    // the node may carry the export's mm-to-m scale; undo it so every dot is DOT_MM across
    const s = node.absoluteScaling;
    dot.scaling.set(DOT_MM / Math.abs(s.x || 1), DOT_MM / Math.abs(s.y || 1), DOT_MM / Math.abs(s.z || 1));
    dot.material = mat;
    dot.renderingGroupId = 1;   // drawn over the body so dots inside the mesh stay visible
    dot.metadata = { bone: bone.name };
    dot.isVisible = false;
    dots.set(bone.name, dot);
  }
  scene.setRenderingAutoClearDepthStencil(1, true);

  let selected: string | null = null;
  // one entry per drag or reset: the bone and the rotation it had before, so undo can put it back
  const history: { node: TransformNode; before: Quaternion }[] = [];
  const remember = (node: TransformNode | undefined) => {
    if (node?.rotationQuaternion) history.push({ node, before: node.rotationQuaternion.clone() });
  };
  gizmos.gizmos.rotationGizmo?.onDragStartObservable.add(() => remember(selected ? nodeOf.get(selected) : undefined));
  const enabled = () => [...dots.values()][0]?.isVisible ?? false;
  const select = (bone: string) => {
    if (selected) dots.get(selected)!.material = mat;
    selected = nodeOf.has(bone) ? bone : null;
    if (selected) dots.get(selected)!.material = picked;
    gizmos.attachToNode(selected ? nodeOf.get(selected)! : null);
    onSelect(selected ?? '');
  };
  scene.onPointerDown = () => {
    if (!enabled()) return;
    const hit = scene.pick(scene.pointerX, scene.pointerY, (m) => !!m.metadata?.bone);
    if (hit?.pickedMesh) select(hit.pickedMesh.metadata.bone as string);
  };

  const order = skeleton.bones.filter((b) => nodeOf.has(b.name));
  const worldOf = () => {
    order.forEach((b) => nodeOf.get(b.name)!.computeWorldMatrix(true));
    return new Map(order.map((b) => [b.name, nodeOf.get(b.name)!.getWorldMatrix().clone()]));
  };
  /** Every bone's world matrix at rest. Side effect: none, the pose is put back before it returns. */
  const restWorlds = () => {
    const kept = order.map((b) => {
      const node = nodeOf.get(b.name)!;
      return { node, q: node.rotationQuaternion?.clone(), p: node.position.clone(), s: node.scaling.clone() };
    });
    order.forEach((b) => {
      const node = nodeOf.get(b.name)!;
      b.getRestMatrix().decompose(node.scaling, node.rotationQuaternion ?? undefined, node.position);
    });
    const rest = worldOf();
    kept.forEach(({ node, q, p, s }) => { if (q) node.rotationQuaternion!.copyFrom(q); node.position.copyFrom(p); node.scaling.copyFrom(s); });
    worldOf();
    return rest;
  };
  const linear = (m: Matrix) => { const c = m.clone(); c.setTranslationFromFloats(0, 0, 0); return c; };

  return {
    bones: [...dots.keys()],
    select,
    setEnabled(on) {
      dots.forEach((d) => { d.isVisible = on; });
      if (!on) select('');
    },
    resetSelected() {
      const bone = skeleton.bones.find((b) => b.name === selected);
      const node = selected ? nodeOf.get(selected) : undefined;
      if (bone && node) remember(node);
      if (bone && node) bone.getRestMatrix().decompose(node.scaling, node.rotationQuaternion ?? undefined, node.position);
    },
    mirrorSelected() {
      const twin = selected?.endsWith('.L') ? selected.replace(/\.L$/, '.R') : selected?.endsWith('.R') ? selected.replace(/\.R$/, '.L') : null;
      const node = twin ? nodeOf.get(twin) : undefined;
      if (!selected || !twin || !node?.rotationQuaternion) return false;
      // Row-vector maths, all in world space: the picked bone's turn from rest is D = rest^-1 * now; the twin gets
      // S * D * S, S the mirror across the dog's midline (found from the two bones' rest heads, so the glTF root's
      // handedness flip and mm scale need no special case); then its local turn = wanted world * parent world^-1.
      const rest = restWorlds();
      const now = worldOf();
      const n = rest.get(selected)!.getTranslation().subtract(rest.get(twin)!.getTranslation());
      if (n.lengthSquared() < 1e-9) return false;
      n.normalize();
      const S = Matrix.FromValues(
        1 - 2 * n.x * n.x, -2 * n.x * n.y, -2 * n.x * n.z, 0,
        -2 * n.y * n.x, 1 - 2 * n.y * n.y, -2 * n.y * n.z, 0,
        -2 * n.z * n.x, -2 * n.z * n.y, 1 - 2 * n.z * n.z, 0,
        0, 0, 0, 1);
      const turn = Matrix.Invert(linear(rest.get(selected)!)).multiply(linear(now.get(selected)!));
      const wanted = linear(rest.get(twin)!).multiply(S.multiply(turn).multiply(S));
      const parent = node.parent ? linear((node.parent as TransformNode).getWorldMatrix()) : Matrix.Identity();
      const q = new Quaternion();
      wanted.multiply(Matrix.Invert(parent)).decompose(new Vector3(), q, new Vector3());
      remember(node);
      node.rotationQuaternion.copyFrom(q);
      return true;
    },
    undo() {
      const step = history.pop();
      step?.node.rotationQuaternion?.copyFrom(step.before);
      return !!step;
    },
    clearHistory() { history.length = 0; },
    async save(name, from) {
      // world = posed, restWorld = the same bone at rest, both as the page has them (column-major 4x4).
      // TRAP: the page's axes, units and origin differ from Blender's; the importer fits the mapping from restWorld,
      // so a save without restWorld cannot be read back (blender/import_saved_pose.py).
      const posed = new Map([...worldOf()].map(([k, m]) => [k, Array.from(m.asArray())]));
      const rest = new Map([...restWorlds()].map(([k, m]) => [k, Array.from(m.asArray())]));
      const bones: Record<string, { world: number[]; restWorld: number[] }> = {};
      order.forEach((b) => { bones[b.name] = { world: posed.get(b.name)!, restWorld: rest.get(b.name)! }; });
      const body = JSON.stringify({ name, from, savedAt: new Date().toISOString(), bones }, null, 1);
      const response = await fetch(`${import.meta.env.BASE_URL}__pose-save?name=${encodeURIComponent(name)}`, { method: 'POST', body });
      if (!response.ok) throw new Error(await response.text());
      return response.text();
    },
  };
}

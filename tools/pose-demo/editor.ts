// Pose editor for the demo page: click a bone dot, turn it with the rotate rings, save the pose to a JSON file that
// Claude reads back into blender/export_pose_demo.py (owner, 2026-12-17: "let me edit pose and save it so u know").
// Saved file: tools/pose-demo/saved/<name>.json, written by the dev server (vite.config.ts savePoses).
import {
  Color3, GizmoManager, MeshBuilder, Quaternion, StandardMaterial, type Mesh, type Scene, type Skeleton, type TransformNode,
} from '@babylonjs/core';

const DOT_MM = 7;   // dot size; the dachshund is ~600 mm long, so this stays clickable without hiding the body

export interface PoseEditor {
  setEnabled(on: boolean): void;
  /** Writes every bone's local rotation and world matrix; `from` names the pose and face it started from. */
  save(name: string, from: string): Promise<string>;
  resetSelected(): void;
  /** Puts back the bone turned by the last drag or reset; false when there is nothing left to undo. */
  undo(): boolean;
  /** Forgets the undo history: a pose button rebuilds the skeleton, so old steps would land on the wrong pose. */
  clearHistory(): void;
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
  const dots: Mesh[] = [];
  const nodeOf = new Map<string, TransformNode>();
  for (const bone of skeleton.bones) {
    const node = bone.getTransformNode();
    if (!node) continue;
    nodeOf.set(bone.name, node);
    const dot = MeshBuilder.CreateSphere(`dot:${bone.name}`, { diameter: 1 }, scene);
    dot.parent = node;
    // the node may carry the export's mm-to-m scale; undo it so every dot is DOT_MM across
    const s = node.absoluteScaling;
    dot.scaling.set(DOT_MM / Math.abs(s.x || 1), DOT_MM / Math.abs(s.y || 1), DOT_MM / Math.abs(s.z || 1));
    dot.material = mat;
    dot.renderingGroupId = 1;   // drawn over the body so dots inside the mesh stay visible
    dot.metadata = { bone: bone.name };
    dot.isVisible = false;
    dots.push(dot);
  }
  scene.setRenderingAutoClearDepthStencil(1, true);

  let selected: string | null = null;
  // one entry per drag or reset: the bone and the rotation it had before, so undo can put it back
  const history: { node: TransformNode; before: Quaternion }[] = [];
  const remember = (node: TransformNode | undefined) => {
    if (node?.rotationQuaternion) history.push({ node, before: node.rotationQuaternion.clone() });
  };
  gizmos.gizmos.rotationGizmo?.onDragStartObservable.add(() => remember(selected ? nodeOf.get(selected) : undefined));
  scene.onPointerDown = (_e, _hit) => {
    if (!dots[0]?.isVisible) return;
    const hit = scene.pick(scene.pointerX, scene.pointerY, (m) => !!m.metadata?.bone);
    if (!hit?.pickedMesh) return;
    selected = hit.pickedMesh.metadata.bone as string;
    gizmos.attachToNode(nodeOf.get(selected) ?? null);
    onSelect(selected);
  };

  return {
    setEnabled(on) {
      dots.forEach((d) => { d.isVisible = on; });
      if (!on) { gizmos.attachToNode(null); selected = null; onSelect(''); }
    },
    resetSelected() {
      const bone = skeleton.bones.find((b) => b.name === selected);
      const node = selected ? nodeOf.get(selected) : undefined;
      if (bone && node) remember(node);
      if (bone && node) bone.getRestMatrix().decompose(node.scaling, node.rotationQuaternion ?? undefined, node.position);
    },
    undo() {
      const step = history.pop();
      step?.node.rotationQuaternion?.copyFrom(step.before);
      return !!step;
    },
    clearHistory() { history.length = 0; },
    async save(name, from) {
      // rest + local (glTF node space, x y z w) is enough to rebuild the pose; world is kept for checking positions
      const bones: Record<string, { rest: number[]; local: number[]; world: number[] }> = {};
      for (const bone of skeleton.bones) {
        const node = nodeOf.get(bone.name);
        if (!node) continue;
        node.computeWorldMatrix(true);
        const q = node.rotationQuaternion;
        const r = new Quaternion();
        bone.getRestMatrix().decompose(undefined, r);
        bones[bone.name] = { rest: [r.x, r.y, r.z, r.w], local: q ? [q.x, q.y, q.z, q.w] : [], world: Array.from(node.getWorldMatrix().asArray()) };
      }
      const body = JSON.stringify({ name, from, savedAt: new Date().toISOString(), bones }, null, 1);
      const response = await fetch(`${import.meta.env.BASE_URL}__pose-save?name=${encodeURIComponent(name)}`, { method: 'POST', body });
      if (!response.ok) throw new Error(await response.text());
      return response.text();
    },
  };
}

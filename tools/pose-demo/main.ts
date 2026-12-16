// Pose demo page: loads the exported dog and applies one pose clip plus one face clip at a time.
// TRAP: a clip keys only its own bones, so the skeleton goes back to rest before each change (export_pose_demo.py).
import '@babylonjs/loaders/glTF';
import {
  AnimationGroup, ArcRotateCamera, Color3, Color4, Engine, HemisphericLight, DirectionalLight, MeshBuilder, Quaternion, Scene,
  SceneLoader, SkeletonViewer, StandardMaterial, Vector3, type AbstractMesh, type Skeleton,
} from '@babylonjs/core';
import { createPoseEditor, type PoseEditor, type RingSpace } from './editor';

const canvas = document.getElementById('view') as HTMLCanvasElement;
const status = document.getElementById('status')!;
const engine = new Engine(canvas, true, { preserveDrawingBuffer: true });
const scene = new Scene(engine);
(window as unknown as { scene: Scene }).scene = scene; // for poking at it from devtools
scene.clearColor = new Color4(0.16, 0.17, 0.19, 1);
const camera = new ArcRotateCamera('cam', -Math.PI / 4, 1.25, 1000, Vector3.Zero(), scene);
camera.attachControl(canvas, true);
camera.wheelPrecision = 0.5;
camera.minZ = 1;
new HemisphericLight('sky', new Vector3(0, 1, 0), scene).intensity = 0.7;
const sun = new DirectionalLight('sun', new Vector3(-0.5, -1, 0.6), scene);
sun.intensity = 0.8;

let groups: Record<string, AnimationGroup> = {};
let skeleton: Skeleton | null = null;
let meshes: AbstractMesh[] = [];
let viewer: SkeletonViewer | null = null;
let editor: PoseEditor | null = null;
let floorY = 0;   // the ground's height, set from the dog's rest pose on load
const current = { pose: 'stand', face: 'neutral' };

function apply(): void {
  Object.values(groups).forEach((g) => g.stop());
  skeleton?.returnToRest();
  // The glTF loader drives transform nodes, not the skeleton's bones directly: reset those too.
  skeleton?.bones.forEach((b) => {
    const node = b.getTransformNode();
    if (node) {
      const rest = b.getRestMatrix();
      rest.decompose(node.scaling, node.rotationQuaternion ?? undefined, node.position);
    }
  });
  for (const name of [`pose_${current.pose}`, `face_${current.face}`]) {
    const g = groups[name];
    if (g) { g.start(false, 1, g.from, g.from); g.goToFrame(g.from); g.pause(); }
  }
  document.querySelectorAll('aside button[data-kind]').forEach((b) => {
    const el = b as HTMLButtonElement;
    el.classList.toggle('on', current[el.dataset.kind as 'pose' | 'face'] === el.dataset.name);
  });
  status.textContent = `${current.pose} + ${current.face}`;
}

function addButtons(kind: 'pose' | 'face', names: string[]): void {
  const box = document.getElementById(`${kind}s`)!;
  for (const name of names) {
    const b = document.createElement('button');
    b.textContent = name.replace(/_/g, ' ');
    b.dataset.kind = kind;
    b.dataset.name = name;
    b.onclick = () => { current[kind] = name; editor?.clearHistory(); apply(); };
    box.appendChild(b);
  }
}

/** tail_root turns half as far as tail.01 off the pelvis (same rule as export_pose_demo.half_tail_root), every frame,
 *  so a tail turned by hand bends at the root in two half steps instead of pinching. Both share the pelvis as
 *  parent and the same rest, so halfway is a slerp of their local rotations. */
function followTailRoot(): void {
  const node = (name: string) => skeleton?.bones.find((b) => b.name === name)?.getTransformNode() ?? null;
  const helper = node('tail_root');
  const tail = node('tail.01');
  const restBone = skeleton?.bones.find((b) => b.name === 'tail_root');
  if (!helper?.rotationQuaternion || !tail?.rotationQuaternion || !restBone) return;
  const rest = new Quaternion();
  restBone.getRestMatrix().decompose(undefined, rest);
  scene.onAfterAnimationsObservable.add(() => {
    Quaternion.SlerpToRef(rest, tail.rotationQuaternion!, 0.5, helper.rotationQuaternion!);
  });
}

function frame(alpha: number, beta: number): void {
  camera.alpha = alpha;
  camera.beta = beta;
}

// TRAP: the GLB is re-exported in place; without the stamp the browser kept showing the old poses (owner, 2026-12-17)
SceneLoader.ImportMeshAsync('', './', `dachshund.glb?v=${Date.now()}`, scene, undefined, '.glb').then((result) => {
  meshes = result.meshes;
  skeleton = result.skeletons[0] ?? null;
  groups = Object.fromEntries(result.animationGroups.map((g) => [g.name, g]));
  // The exporter writes every bone into every clip, so a face clip would put the body back at rest. Keep only the
  // face clip channels that move off rest (read now, before anything has played).
  for (const [name, g] of Object.entries(groups)) {
    if (!name.startsWith('face_')) continue;
    const kept = new AnimationGroup(name, scene);
    for (const { animation, target } of g.targetedAnimations) {
      const rest = target[animation.targetProperty];
      const value = animation.getKeys()[0]?.value;
      if (rest && value && !(rest.equalsWithEpsilon ? rest.equalsWithEpsilon(value, 1e-4) : rest === value)) kept.addTargetedAnimation(animation, target);
    }
    g.dispose();
    groups[name] = kept;
  }
  const mat = new StandardMaterial('clay', scene);
  mat.diffuseColor = new Color3(0.78, 0.66, 0.52);
  mat.specularColor = new Color3(0.1, 0.1, 0.1);
  meshes.forEach((m) => { if (m.getTotalVertices() > 0) m.material = mat; });
  const { min, max } = result.meshes[0].getHierarchyBoundingVectors();
  camera.target = min.add(max).scale(0.5);
  camera.radius = max.subtract(min).length() * 1.3;
  const ground = MeshBuilder.CreateGround('ground', { width: 2000, height: 2000 }, scene);
  ground.position.y = floorY = min.y;
  const gm = new StandardMaterial('g', scene);
  gm.diffuseColor = new Color3(0.22, 0.24, 0.26);
  ground.material = gm;
  addButtons('pose', Object.keys(groups).filter((n) => n.startsWith('pose_')).map((n) => n.slice(5)));
  addButtons('face', Object.keys(groups).filter((n) => n.startsWith('face_')).map((n) => n.slice(5)));
  apply();
  followTailRoot();
  const list = document.getElementById('bone-list') as HTMLSelectElement;
  if (skeleton) editor = createPoseEditor(scene, skeleton, (bone) => { list.value = bone; });
  editor?.bones.forEach((name) => list.add(new Option(name.replace(/_/g, ' '), name)));
  list.onchange = () => {
    const edit = document.getElementById('edit') as HTMLInputElement;
    if (!edit.checked) { edit.checked = true; editor?.setEnabled(true); }
    editor?.select(list.value);
  };
}).catch((e) => { status.textContent = `Load failed: ${e}`; });

(document.getElementById('wire') as HTMLInputElement).onchange = (e) => {
  const on = (e.target as HTMLInputElement).checked;
  meshes.forEach((m) => { if (m.material) m.material.wireframe = on; });
};
(document.getElementById('bones') as HTMLInputElement).onchange = (e) => {
  const on = (e.target as HTMLInputElement).checked;
  viewer?.dispose();
  viewer = null;
  const skinned = meshes.find((m) => m.skeleton);
  if (on && skinned && skeleton) {
    viewer = new SkeletonViewer(skeleton, skinned, scene, false, 3, { displayMode: SkeletonViewer.DISPLAY_LINES });
    viewer.isEnabled = true;
  }
};
(document.getElementById('edit') as HTMLInputElement).onchange = (e) => editor?.setEnabled((e.target as HTMLInputElement).checked);
document.getElementById('reset-bone')!.onclick = () => editor?.resetSelected();
// copies the picked bone's turn onto its .L/.R twin (owner: "add a way to mirror bone")
document.getElementById('mirror-bone')!.onclick = () => { if (editor && !editor.mirrorSelected()) status.textContent = 'Pick a .L or .R bone to mirror.'; };
(document.getElementById('ring-space') as HTMLSelectElement).onchange = (e) => editor?.setRingSpace((e.target as HTMLSelectElement).value as RingSpace);
document.getElementById('floor')!.onclick = () => {
  if (editor) status.textContent = `Moved the dog ${editor.dropToFloor(floorY).toFixed(1)} mm to the floor`;
};
const undo = () => { if (editor && !editor.undo()) status.textContent = 'Nothing to undo'; };
document.getElementById('undo')!.onclick = undo;
window.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && !(e.target instanceof HTMLInputElement)) { e.preventDefault(); undo(); }
});
document.getElementById('save')!.onclick = () => {
  const input = document.getElementById('pose-name') as HTMLInputElement;
  const name = input.value.trim() || `${current.pose}_fix`;
  editor?.save(name, `${current.pose} + ${current.face}`)
    .then((file) => { status.textContent = `Saved ${file}`; })
    .catch((e) => { status.textContent = `Save failed: ${e.message}`; });
};
document.getElementById('side')!.onclick = () => frame(0, Math.PI / 2.1);
document.getElementById('front')!.onclick = () => frame(-Math.PI / 2, Math.PI / 2.1);
document.getElementById('top')!.onclick = () => frame(-Math.PI / 4, 1.1);

engine.runRenderLoop(() => scene.render());
window.addEventListener('resize', () => engine.resize());

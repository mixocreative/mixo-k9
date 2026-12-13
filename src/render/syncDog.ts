// Keeps the dog in the viewport the same as the project: shows the loaded breed, and after every change of fit,
// pose or parts resolves the new state with the engine and hands it to the scene. The coat's colours and the
// brush are syncCoat.ts, the posing handles syncPose.ts; this starts both.
// The scene lives outside React (spec §01), so this subscribes to the stores itself instead of rendering.
// No Babylon import here: it talks to the scene only through the Viewport.
import type { MeshData } from '../contracts/meshData';
import { transferColours } from '../engine/export/transferColour';
import { resolveMorphWeights } from '../engine/fit/applyFit';
import { poseParts, prepareParts, type PreparedParts } from '../engine/parts/joinParts';
import { resolveDogState, type DogState } from '../engine/resolveDogState';
import { useBreeds, type LoadedBreed } from '../state/breedStore';
import { loadChosenParts } from '../state/chosenParts';
import { useProject } from '../state/projectStore';
import { useSession } from '../state/sessionStore';
import type { Viewport } from './renderScene';
import { startCoatSync } from './syncCoat';
import { startPoseSync } from './syncPose';

/**
 * Input: the running viewport, and a callback told when a dog is first on show or could not be shown.
 * Output: a function that stops the sync. Side effects: store subscriptions; drives the viewport.
 * Trap: the pose is resolved here on the mesh that is ON SHOW, with the same engine code the export runs on the
 * detail mesh (R17). Do not pose the scene any other way, or what is seen and what is printed drift apart.
 * Trap: two meshes are shown in turn. The preview LOD comes first (a third of the bytes); the detail mesh
 * replaces it when it has loaded, without moving the camera, because the coat's pattern and paint are per
 * vertex of the detail mesh (syncCoat.ts). Everything below works on whichever is on show.
 */
export function startDogSync(viewport: Viewport, onShown: (ok: boolean) => void): () => void {
  let shown: { loaded: LoadedBreed; mesh: MeshData } | null = null;
  // The chosen ear and tail parts, fitted to the mesh on show; null when the dog wears its own.
  let parts: PreparedParts | null = null;
  let partsAsked = 0;
  // What the last drive worked out: the parts are drawn from it and from the coat.
  let state: DogState | null = null;

  const drawParts = () => {
    const rgb = coat.colours();
    if (!parts || !state || !shown || !rgb) return;
    // A part has no coat of its own yet: each of its vertices takes the colour of the body nearest it, its own
    // ears and tail included, by the function the export colours the file with. So a swapped ear is seen in the
    // colour it will print in.
    const shape = poseParts(parts, state);
    viewport.showParts(shape, transferColours({ positions: state.positions, indices: shown.mesh.indices }, rgb, shape.positions));
  };
  // Not on every dab of a stroke (it recolours the parts whole): when the coat is recomposed, and when a stroke ends.
  const coat = startCoatSync(viewport, drawParts);
  // The posing handles follow the joints the engine solved (syncPose.ts).
  const posing = startPoseSync(viewport);

  const drive = () => {
    if (!shown) return;
    const { mesh } = shown;
    const { fit, pose } = useProject.getState();
    const morphNames = mesh.morphs.map((morph) => morph.name);
    state = resolveDogState(mesh, resolveMorphWeights(morphNames, fit), pose);
    viewport.driveDog({ morphNames, morphWeights: state.morphWeights, jointNames: mesh.skeleton.names, localRotations: state.localRotations, localTranslations: state.localTranslations, liftM: state.liftM });
    // The brush hits the triangles that are drawn: not the dog's own ear under a swapped one.
    coat.setPosed(state.positions, parts ? parts.cut.indices : mesh.indices);
    posing.setPosed(mesh, state);
    drawParts();
  };
  /**
   * Fits the project's parts to the mesh on show, cuts the body where they go, and draws.
   * Trap: the solids are fetched, so this finishes later; a newer call (another part, another mesh) wins.
   */
  const fitParts = () => {
    const [mine, on] = [++partsAsked, shown];
    if (!on) return;
    loadChosenParts(useProject.getState().parts).then((chosen) => {
      if (mine !== partsAsked || on !== shown) return;
      parts = chosen.length > 0 ? prepareParts(on.mesh, chosen) : null;
      viewport.cutBody(parts ? parts.cut.indices : on.mesh.indices);
      if (!parts) viewport.showParts(null, new Float32Array(0));
      if (state) coat.setPosed(state.positions, parts ? parts.cut.indices : on.mesh.indices);
      drawParts();
    }).catch((error: unknown) => console.error('[viewport]', error));
  };
  const show = (loaded: LoadedBreed | null) => {
    if (!loaded) return;
    const sameDog = shown?.loaded.breed === loaded.breed;
    const glb = loaded.detail?.glb ?? loaded.previewGlb;
    // slice: Babylon may keep or detach the bytes it is given; the store's copy stays whole for a later reload.
    viewport.loadBreedGlb(glb.slice(0), sameDog).then(() => {
      if (useBreeds.getState().loaded !== loaded) return; // a newer breed, or this one's detail mesh, is already on its way
      shown = { loaded, mesh: loaded.detail?.mesh ?? loaded.previewMesh };
      parts = null; // fitted to the mesh that just left
      drive();
      coat.setMesh({ mesh: shown.mesh, topologyRevision: loaded.detail ? loaded.breed.manifest.topologyRevision : null });
      fitParts();
      onShown(true);
    }).catch((error: unknown) => {
      console.error('[viewport]', error);
      onShown(false);
    });
  };

  show(useBreeds.getState().loaded);
  const stopBreeds = useBreeds.subscribe((breeds, before) => { if (breeds.loaded !== before.loaded) show(breeds.loaded); });
  const stopProject = useProject.subscribe((project, before) => {
    if (project.fit !== before.fit || project.pose !== before.pose) drive();
    if (project.parts !== before.parts) fitParts();
  });
  const stopView = useSession.subscribe((session, before) => {
    if (session.viewAsk && session.viewAsk !== before.viewAsk) viewport.setView(session.viewAsk.view);
    // The owner's photo lines up with the dog from its own side only: the camera is held there while it shows.
    if (session.photoView !== before.photoView) viewport.lockView(session.photoView);
  });
  return () => { stopBreeds(); stopProject(); stopView(); coat.stop(); posing.stop(); };
}

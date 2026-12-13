// Keeps the dog in the viewport the same as the project: shows the loaded breed, and after every change of fit,
// pose, parts or colour resolves the new state with the engine and hands it to the scene.
// The scene lives outside React (spec §01), so this subscribes to the stores itself instead of rendering.
// No Babylon import here: it talks to the scene only through the Viewport.
import { mixCoatColours } from '../engine/colour/mixCoatColour';
import { resolveMorphWeights } from '../engine/fit/applyFit';
import { poseParts, prepareParts, type PreparedParts } from '../engine/parts/joinParts';
import { resolveDogState, type DogState } from '../engine/resolveDogState';
import { useBreeds, type LoadedBreed } from '../state/breedStore';
import { loadChosenParts } from '../state/chosenParts';
import { useProject } from '../state/projectStore';
import type { Viewport } from './renderScene';

/**
 * Input: the running viewport, and a callback told when a dog is first on show or could not be shown.
 * Output: a function that stops the sync. Side effects: store subscriptions; drives the viewport.
 * Trap: the pose is resolved on the PREVIEW mesh here, with the same engine code the export runs on the detail
 * mesh (R17). Do not pose the scene any other way, or what is seen and what is printed drift apart.
 */
export function startDogSync(viewport: Viewport, onShown: (ok: boolean) => void): () => void {
  let shown: LoadedBreed | null = null;
  // The chosen ear and tail parts, fitted to the breed on show; null when the dog wears its own.
  let parts: PreparedParts | null = null;
  let partsAsked = 0;

  // What the last drive and the last paint worked out: the parts are drawn from both.
  let state: DogState | null = null;
  let coat: Float32Array | null = null;

  const drawParts = () => {
    if (!parts || !state) return;
    // A part has no colours of its own: it takes the coat's, as mixed at the skin it replaces.
    const from = Math.max(0, parts.fitted[0]?.own.indexOf(1) ?? 0) * 3;
    viewport.showParts(poseParts(parts, state), coat ? Array.from(coat.subarray(from, from + 3)) : [1, 1, 1]);
  };
  const drive = () => {
    if (!shown) return;
    const mesh = shown.previewMesh;
    const { fit, pose } = useProject.getState();
    const morphNames = mesh.morphs.map((morph) => morph.name);
    state = resolveDogState(mesh, resolveMorphWeights(morphNames, fit), pose);
    viewport.driveDog({ morphNames, morphWeights: state.morphWeights, jointNames: mesh.skeleton.names, localRotations: state.localRotations, liftM: state.liftM });
    drawParts();
  };
  const paint = () => {
    if (!shown?.previewMesh.colours) return;
    coat = mixCoatColours(shown.previewMesh.colours, useProject.getState().colour);
    viewport.paintDog(coat);
    drawParts();
  };
  /**
   * Fits the project's parts to the breed on show, cuts the body where they go, and draws.
   * Trap: the solids are fetched, so this finishes later; a newer call (another part, another breed) wins.
   */
  const fitParts = () => {
    const [mine, breed] = [++partsAsked, shown];
    if (!breed) return;
    loadChosenParts(useProject.getState().parts).then((chosen) => {
      if (mine !== partsAsked || breed !== shown) return;
      parts = chosen.length > 0 ? prepareParts(breed.previewMesh, chosen) : null;
      viewport.cutBody(parts ? parts.cut.indices : breed.previewMesh.indices);
      if (!parts) viewport.showParts(null, []);
      drawParts();
    }).catch((error: unknown) => console.error('[viewport]', error));
  };
  const show = (loaded: LoadedBreed | null) => {
    if (!loaded) return;
    // slice: Babylon may keep or detach the bytes it is given; the store's copy stays whole for a later reload.
    viewport.loadBreedGlb(loaded.previewGlb.slice(0)).then(() => {
      if (useBreeds.getState().loaded !== loaded) return; // a newer breed is already on its way
      shown = loaded;
      parts = null; // fitted to the breed that just left
      coat = null;
      drive();
      paint();
      fitParts();
      onShown(true);
    }).catch((error: unknown) => {
      console.error('[viewport]', error);
      onShown(false);
    });
  };

  show(useBreeds.getState().loaded);
  const stopBreeds = useBreeds.subscribe((state, before) => { if (state.loaded !== before.loaded) show(state.loaded); });
  const stopProject = useProject.subscribe((project, before) => {
    if (project.fit !== before.fit || project.pose !== before.pose) drive();
    if (project.colour !== before.colour) paint();
    if (project.parts !== before.parts) fitParts();
  });
  return () => { stopBreeds(); stopProject(); };
}

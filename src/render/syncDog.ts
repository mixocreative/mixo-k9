// Keeps the dog in the viewport the same as the project: shows the loaded breed, and after every change of fit,
// pose or colour resolves the new state with the engine and hands it to the scene.
// The scene lives outside React (spec §01), so this subscribes to the stores itself instead of rendering.
// No Babylon import here: it talks to the scene only through the Viewport.
import { mixCoatColours } from '../engine/colour/mixCoatColour';
import { resolveMorphWeights } from '../engine/fit/applyFit';
import { resolveDogState } from '../engine/resolveDogState';
import { useBreeds, type LoadedBreed } from '../state/breedStore';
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

  const drive = () => {
    if (!shown) return;
    const mesh = shown.previewMesh;
    const { fit, pose } = useProject.getState();
    const morphNames = mesh.morphs.map((morph) => morph.name);
    const state = resolveDogState(mesh, resolveMorphWeights(morphNames, fit), pose);
    viewport.driveDog({ morphNames, morphWeights: state.morphWeights, jointNames: mesh.skeleton.names, localRotations: state.localRotations, liftM: state.liftM });
  };
  const paint = () => {
    if (shown?.previewMesh.colours) viewport.paintDog(mixCoatColours(shown.previewMesh.colours, useProject.getState().colour));
  };
  const show = (loaded: LoadedBreed | null) => {
    if (!loaded) return;
    // slice: Babylon may keep or detach the bytes it is given; the store's copy stays whole for a later reload.
    viewport.loadBreedGlb(loaded.previewGlb.slice(0)).then(() => {
      if (useBreeds.getState().loaded !== loaded) return; // a newer breed is already on its way
      shown = loaded;
      drive();
      paint();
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
  });
  return () => { stopBreeds(); stopProject(); };
}

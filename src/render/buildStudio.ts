// Lights the scene and lays the contact shadow under the dog: a soft key, a fill, no grid (D-UI-1: minimal).
// The background is not drawn here: the scene clears to transparent and the page's own .viewport background
// (shell.css, palette roles) shows through, so the 3D view and the page can never disagree on a colour.
import '@babylonjs/core/Engines/Extensions/engine.dynamicTexture';
import { DirectionalLight } from '@babylonjs/core/Lights/directionalLight';
import { HemisphericLight } from '@babylonjs/core/Lights/hemisphericLight';
import { StandardMaterial } from '@babylonjs/core/Materials/standardMaterial';
import { DynamicTexture } from '@babylonjs/core/Materials/Textures/dynamicTexture';
import { Color3, Color4 } from '@babylonjs/core/Maths/math.color';
import { Vector3 } from '@babylonjs/core/Maths/math.vector';
import { CreateDisc } from '@babylonjs/core/Meshes/Builders/discBuilder';
import type { Scene } from '@babylonjs/core/scene';
import type { BoundsM } from './frameCamera';
import { readRole } from './roleColors';

const SHADOW_TEXTURE_PX = 128;
const SHADOW_STRENGTH = 0.32;
/** The shadow reaches this much past the dog's footprint, where it has faded to nothing. */
const SHADOW_SPREAD = 1.5;
/** Lifted off y = 0 so the shadow and a future floor never fight for the same depth. */
const SHADOW_LIFT_M = 0.001;

export interface Studio {
  /** Sizes the contact shadow to the footprint of `bounds` and shows it. */
  placeShadow(bounds: BoundsM): void;
}

/** Input: an empty scene. Output: the studio. Side effects: adds two lights and one hidden disc to the scene. */
export function buildStudio(scene: Scene): Studio {
  scene.clearColor = new Color4(0, 0, 0, 0);

  const fill = new HemisphericLight('fill', Vector3.Up(), scene);
  fill.intensity = 0.75;
  fill.groundColor = Color3.Gray(); // light bounced off a pale floor, so the belly is not a black hole
  const key = new DirectionalLight('key', new Vector3(-0.5, -1, -0.6), scene);
  key.intensity = 1.6;

  // shortcut: a soft blob sized to the rest footprint, not a cast shadow, so it does not follow a pose (a
  // lifted paw keeps its shade). Upgrade to a shadow map when Pose ships and the difference shows.
  const texture = new DynamicTexture('contactShadow', SHADOW_TEXTURE_PX, scene, true);
  const half = SHADOW_TEXTURE_PX / 2;
  const context = texture.getContext();
  const fade = context.createRadialGradient(half, half, 0, half, half, half);
  fade.addColorStop(0, readRole('--ink'));
  fade.addColorStop(1, 'transparent');
  context.fillStyle = fade;
  context.fillRect(0, 0, SHADOW_TEXTURE_PX, SHADOW_TEXTURE_PX);
  texture.update();
  texture.hasAlpha = true;

  const material = new StandardMaterial('contactShadow', scene);
  material.disableLighting = true;
  material.emissiveTexture = texture;
  material.opacityTexture = texture;
  material.alpha = SHADOW_STRENGTH;
  material.backFaceCulling = false;

  const shadow = CreateDisc('contactShadow', { radius: 1, tessellation: 48 }, scene);
  shadow.rotation.x = Math.PI / 2; // the disc is built upright; lay it on the floor
  shadow.material = material;
  shadow.isPickable = false;
  shadow.setEnabled(false);

  return {
    placeShadow(bounds) {
      shadow.position.set((bounds.min[0] + bounds.max[0]) / 2, SHADOW_LIFT_M, (bounds.min[2] + bounds.max[2]) / 2);
      // Trap: the disc lies down, so its local y is the world's z.
      shadow.scaling.x = ((bounds.max[0] - bounds.min[0]) / 2) * SHADOW_SPREAD;
      shadow.scaling.y = ((bounds.max[2] - bounds.min[2]) / 2) * SHADOW_SPREAD;
      shadow.setEnabled(true);
    },
  };
}

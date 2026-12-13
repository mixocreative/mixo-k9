// Draws the owner's photo of their dog over the 3D view, half see-through, where the project says it sits on
// the dog (spec §04B "Photos of the owner's dog"), and takes the press that picks a colour or a neutral spot
// from it. A 2D canvas over the scene's own: redrawn after every frame the scene draws, so it follows a zoom.
// Trap: the photo is shown as taken. White balance changes the colours TAKEN from it, not the picture.
import { useEffect, useRef, type PointerEvent } from 'react';
import { balanceFrom, placePhoto, samplePhoto } from '../engine/colour/photoProjection';
import { setBrush } from '../state/paintStore';
import { loadPhoto, type LoadedPhoto } from '../state/photoPixels';
import { adjustPhoto, useProject } from '../state/projectStore';
import { setPhotoTool, useSession } from '../state/sessionStore';
import type { Viewport } from './renderScene';

/** Half the side of the square a picked colour is the mean of, in photo pixels: 5 × 5 for a coat colour, wider for the neutral spot. */
const PICK_RADIUS_PX = 2;
const NEUTRAL_RADIUS_PX = 4;

export function PhotoOverlay({ viewport }: { viewport: Viewport | null }) {
  const view = useSession((session) => session.photoView);
  const tool = useSession((session) => session.photoTool);
  const photo = useProject((project) => (view ? project.photos[view] : undefined));
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!viewport || !canvas || !view || !photo) return;
    let loaded: LoadedPhoto | null = null;
    let gone = false;
    const draw = () => {
      const box = canvas.getBoundingClientRect();
      // Setting the size clears the canvas, so set it only when it changed.
      if (canvas.width !== Math.round(box.width) || canvas.height !== Math.round(box.height)) [canvas.width, canvas.height] = [Math.round(box.width), Math.round(box.height)];
      const context = canvas.getContext('2d')!;
      context.clearRect(0, 0, canvas.width, canvas.height);
      if (!loaded) return;
      const { camera, middleM } = viewport.getView();
      const rect = placePhoto(camera, view, middleM, photo.place, photo.aspect);
      context.globalAlpha = photo.opacity;
      context.drawImage(loaded.image, rect.x, rect.y, rect.width, rect.height);
    };
    void loadPhoto(photo.dataUrl).then((ready) => {
      if (gone) return;
      loaded = ready;
      draw();
    });
    const stop = viewport.onFrame(draw);
    return () => {
      gone = true;
      stop();
    };
  }, [viewport, view, photo]);

  if (!view || !photo) return null;

  const pick = (event: PointerEvent<HTMLCanvasElement>) => {
    if (!viewport || !tool) return;
    const box = event.currentTarget.getBoundingClientRect();
    const { camera, middleM } = viewport.getView();
    const rect = placePhoto(camera, view, middleM, photo.place, photo.aspect);
    const [u, v] = [(event.clientX - box.left - rect.x) / rect.width, (event.clientY - box.top - rect.y) / rect.height];
    void loadPhoto(photo.dataUrl).then(({ pixels }) => {
      if (tool === 'balance') {
        // From the photo as taken: a balance worked out through the old balance would drift with every press.
        const neutral = samplePhoto(pixels, u, v, NEUTRAL_RADIUS_PX);
        if (neutral) adjustPhoto(view, { balance: balanceFrom(neutral) });
      } else {
        const colour = samplePhoto(pixels, u, v, PICK_RADIUS_PX, photo.balance);
        if (colour) setBrush({ colour: `#${colour.map((byte) => byte.toString(16).padStart(2, '0')).join('')}`, tool: 'brush', look: false });
      }
      // A press beside the photo picks nothing and leaves the tool armed for the next one.
      if (samplePhoto(pixels, u, v, 0)) setPhotoTool(null);
    });
  };

  // While a tool is armed the photo takes the press; otherwise it lets every press through to the dog under it.
  return <canvas ref={canvasRef} className={tool ? 'photo-overlay picking' : 'photo-overlay'} data-ui="viewport.photo" data-tool={tool ?? 'none'} onPointerDown={pick} />;
}

// Turns a picture file the owner chose into the small JPEG a project keeps, and a kept photo back into pixels.
// Everything happens in this browser: the file is read with createImageBitmap and drawn on a canvas; nothing
// is sent anywhere (spec §04B "Photos of the owner's dog": the privacy rule).
import { PHOTO_JPEG_QUALITY, PHOTO_MAX_CHARS, PHOTO_MAX_SIDE_PX } from '../engine/limits';

/** A photo ready to draw and to read colours from. */
export interface LoadedPhoto { image: ImageBitmap; pixels: ImageData }

/**
 * Input: an image file. Output: it scaled so its longer side is at most PHOTO_MAX_SIDE_PX, as a JPEG data URL,
 * and its width / height. Rejects if the browser cannot read the file as a picture.
 * Why scaled: a phone photo is 12 megapixels and 5 MB; the project file and the autosave hold this.
 */
export async function shrinkPhotoFile(file: Blob): Promise<{ dataUrl: string; aspect: number }> {
  // `from-image`: a phone stores a portrait photo sideways with a note to turn it; this turns it.
  const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
  const canvas = document.createElement('canvas');
  // A very busy picture (grass, gravel) can pass PHOTO_MAX_CHARS at full size: then a smaller one is made,
  // because a photo over the limit would be dropped when the project is next opened.
  for (let side = PHOTO_MAX_SIDE_PX; ; side = Math.round(side * 0.8)) {
    const scale = Math.min(1, side / Math.max(bitmap.width, bitmap.height));
    [canvas.width, canvas.height] = [Math.max(1, Math.round(bitmap.width * scale)), Math.max(1, Math.round(bitmap.height * scale))];
    canvas.getContext('2d')!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL('image/jpeg', PHOTO_JPEG_QUALITY);
    if (dataUrl.length <= PHOTO_MAX_CHARS || side < 64) {
      bitmap.close();
      return { dataUrl, aspect: canvas.width / canvas.height };
    }
  }
}

// One decode per photo, however many parts of the app draw or read it. Keyed by the data URL itself: a photo
// is replaced, never edited, so the same text is the same picture. Four at most are alive in a project.
const loaded = new Map<string, Promise<LoadedPhoto>>();

/** The pixels of a photo a project holds. The same promise for the same photo. */
export function loadPhoto(dataUrl: string): Promise<LoadedPhoto> {
  let photo = loaded.get(dataUrl);
  if (!photo) {
    photo = fetch(dataUrl).then((response) => response.blob()).then((blob) => createImageBitmap(blob)).then((image) => {
      const canvas = document.createElement('canvas');
      [canvas.width, canvas.height] = [image.width, image.height];
      const context = canvas.getContext('2d', { willReadFrequently: true })!;
      context.drawImage(image, 0, 0);
      return { image, pixels: context.getImageData(0, 0, image.width, image.height) };
    });
    if (loaded.size >= 8) loaded.clear(); // photos that were replaced: let them go
    loaded.set(dataUrl, photo);
  }
  return photo;
}

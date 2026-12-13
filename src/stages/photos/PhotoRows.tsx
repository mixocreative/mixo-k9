// The rows for the owner's own photos of their dog (spec §04B "Photos of the owner's dog"): one photo per view
// (side, front, back, top), laid half see-through over the dog to compare shape and markings; and, in the
// Paint mode, colours taken from the photo: by eyedropper, or projected onto the dog. Shared by Fit and Paint.
// The photos stay in the project on this device; the rows say so on screen.
import { useEffect, useState } from 'react';
import { VIEW_NAMES, type ViewName } from '../../engine/colour/photoProjection';
import { measureBounds } from '../../engine/export/triangleMesh';
import { useBreeds } from '../../state/breedStore';
import { shrinkPhotoFile } from '../../state/photoPixels';
import { adjustPhoto, setPhoto, useProject } from '../../state/projectStore';
import { askProject, setPhotoTool, showPhoto, useSession } from '../../state/sessionStore';
import { Key } from '../../ui/Key';
import { t, type StringKey } from '../../ui/locale';
import { Slider } from '../../ui/Slider';

const VIEW_LABEL: Record<ViewName, StringKey> = { side: 'view.side', front: 'view.front', back: 'view.back', top: 'view.top' };
/** A new photo starts this many times the dog's height, so the dog in it is near the model's size already. */
const START_HEIGHT_OF_DOG = 1.4;

/** `paint`: also offer the photo's colours (eyedropper, white balance, Project colours), which need the brush's mode. */
export function PhotoRows({ paint }: { paint: boolean }) {
  const photos = useProject((project) => project.photos);
  const shownView = useSession((session) => session.photoView);
  const tool = useSession((session) => session.photoTool);
  const mesh = useBreeds((state) => state.loaded?.previewMesh);
  // Which view the rows below are about. Kept here, not in a store: it is only which row is open.
  const [view, setView] = useState<ViewName>(shownView ?? 'side');
  const [unreadable, setUnreadable] = useState(false);
  const photo = photos[view];
  const shown = shownView === view && photo !== undefined;

  // Leaving the step takes the photo off the dog and frees the camera: the next step has no key to do it.
  useEffect(() => () => showPhoto(null), []);

  const choose = (next: ViewName) => {
    setView(next);
    setUnreadable(false);
    showPhoto(photos[next] ? next : null);
  };
  const add = async (file: File | undefined) => {
    if (!file || !mesh) return;
    try {
      const { dataUrl, aspect } = await shrinkPhotoFile(file);
      const { min, max } = measureBounds(mesh.positions);
      setPhoto(view, { dataUrl, aspect, opacity: 0.5, place: { u: 0, v: 0, height: (max[1] - min[1]) * START_HEIGHT_OF_DOG }, balance: null });
      showPhoto(view);
      setUnreadable(false);
    } catch {
      setUnreadable(true);
    }
  };

  return (
    <>
      <p className="row-label">{t('photos.title')}</p>
      <p className="controls-note" data-ui="photos.privacy">{t('photos.privacy')}</p>
      <div className="choices one-row">
        {VIEW_NAMES.map((name) => (
          <Key key={name} ui={`photos.view.${name}`} className="choice-key" icon={photos[name] ? 'done' : 'new'} label={t(VIEW_LABEL[name])} pressed={view === name} onPress={() => choose(name)} />
        ))}
      </div>
      <label className="file-pick">
        <span>{t(photo ? 'photos.replace' : 'photos.add')}</span>
        {/* key: a fresh input after each photo, so choosing the same file again is still a change. */}
        <input key={photo?.dataUrl.length ?? 0} type="file" data-ui="photos.file" accept="image/*" onChange={(event) => void add(event.target.files?.[0])} />
      </label>
      {unreadable && <p className="note" role="alert" data-ui="photos.error">{t('photos.unreadable')}</p>}
      {photo && (
        <>
          <div className="choices one-row">
            <Key ui="photos.show" className="choice-key" icon={shown ? 'done' : 'go'} label={t('photos.show')} pressed={shown} onPress={() => showPhoto(shown ? null : view)} />
            <Key ui="photos.remove" icon="close" label={t('photos.remove')} onPress={() => { showPhoto(null); setPhoto(view, null); }} />
          </div>
          {shown && (
            <>
              <p className="controls-note">{t('photos.alignNote')}</p>
              <Slider ui="photos.opacity" label={t('photos.opacity')} min={0} max={1} step={0.05} value={photo.opacity} onChange={(opacity) => adjustPhoto(view, { opacity })} />
              <Slider ui="photos.size" label={t('photos.size')} min={0.1} max={3} step={0.01} value={photo.place.height} onChange={(height) => adjustPhoto(view, { place: { ...photo.place, height } })} />
              <Slider ui="photos.across" label={t('photos.across')} min={-1.5} max={1.5} step={0.005} value={photo.place.u} onChange={(u) => adjustPhoto(view, { place: { ...photo.place, u } })} />
              <Slider ui="photos.updown" label={t('photos.updown')} min={-1.5} max={1.5} step={0.005} value={photo.place.v} onChange={(v) => adjustPhoto(view, { place: { ...photo.place, v } })} />
            </>
          )}
          {shown && paint && (
            <>
              <div className="choices">
                <Key ui="photos.pick" className="choice-key" icon={tool === 'pick' ? 'done' : 'go'} label={t('photos.pick')} pressed={tool === 'pick'} onPress={() => setPhotoTool(tool === 'pick' ? null : 'pick')} />
                <Key ui="photos.balance" className="choice-key" icon={tool === 'balance' ? 'done' : 'go'} label={t('photos.balance')} pressed={tool === 'balance'} onPress={() => setPhotoTool(tool === 'balance' ? null : 'balance')} />
                {photo.balance && <Key ui="photos.balanceOff" icon="close" label={t('photos.balanceOff')} onPress={() => adjustPhoto(view, { balance: null })} />}
              </div>
              {tool && <p className="note" data-ui="photos.toolNote">{t(tool === 'pick' ? 'photos.pickNote' : 'photos.balanceNote')}</p>}
              <div className="choices">
                <Key ui="photos.project" icon="go" label={t('photos.project')} onPress={askProject} />
              </div>
              <p className="controls-note">{t('photos.projectNote')}</p>
            </>
          )}
        </>
      )}
    </>
  );
}

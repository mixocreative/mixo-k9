// The Fit step's controls: one slider per fit control the breed's manifest offers, and the shoulder height
// that results, in cm. The slider list is built from the manifest's shape keys, never written here.
import { useMemo } from 'react';
import { listFitControls, resolveMorphWeights } from '../engine/fit/applyFit';
import { measureShoulderHeightM } from '../engine/fit/measureShoulderHeight';
import { useBreeds } from '../state/breedStore';
import { setFit, useProject } from '../state/projectStore';
import { t, tOr } from '../ui/locale';
import { Slider } from '../ui/Slider';

const CM_PER_M = 100;

export function FitPanel() {
  const loaded = useBreeds((state) => state.loaded);
  const fit = useProject((project) => project.fit);
  const shoulderM = useMemo(() => {
    if (!loaded) return null;
    const mesh = loaded.previewMesh;
    return measureShoulderHeightM(mesh, resolveMorphWeights(mesh.morphs.map((morph) => morph.name), fit));
  }, [loaded, fit]);
  if (!loaded) return null;

  return (
    <div className="stage-body">
      {listFitControls(loaded.breed.manifest.shapeKeys ?? []).map(({ id }) => (
        <Slider key={id} ui={`fit.slider.${id}`} label={tOr(`fitControl.${id}`, id)} min={-1} max={1} step={0.05} value={fit[id] ?? 0} onChange={(value) => setFit(id, value)} />
      ))}
      {shoulderM !== null && (
        <p className="readout" data-ui="fit.shoulderHeight">
          <span className="label">{t('fit.shoulderHeight')}</span>
          <span className="value">{(shoulderM * CM_PER_M).toFixed(1)} {t('unit.cm')}</span>
        </p>
      )}
    </div>
  );
}

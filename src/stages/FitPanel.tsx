// The Fit step's controls: one slider per fit control the breed's manifest offers, the shoulder height that
// results, in cm, and the ear and tail parts the breed can wear (spec §04B, D-PARTS-1). The slider list is
// built from the manifest's shape keys and the parts from the catalogue, never written here.
import { useMemo } from 'react';
import type { CatalogueItem, CatalogueKind } from '../catalogue/loadCatalogue';
import { itemFileUrl, itemRef, listItems } from '../catalogue/shippedCatalogue';
import { listFitControls, resolveMorphWeights } from '../engine/fit/applyFit';
import { measureShoulderHeightM } from '../engine/fit/measureShoulderHeight';
import { useBreeds } from '../state/breedStore';
import { setFit, setPart, useProject } from '../state/projectStore';
import { itemName, t, tOr, type StringKey } from '../ui/locale';
import { PartTile } from '../ui/PartTile';
import { Slider } from '../ui/Slider';
import { PhotoRows } from './photos/PhotoRows';

const CM_PER_M = 100;
/** The part rows, in screen order: catalogue kind and the row's word. A new kind of part is one line here. */
const PART_ROWS: [CatalogueKind, StringKey][] = [['ear', 'fit.ears'], ['tail', 'fit.tail']];
/** The sliders grouped for reading, by fit control id; a control listed nowhere follows the groups, headless. */
const FIT_SECTIONS: [StringKey, string[]][] = [
  ['fit.section.body', ['fit.build', 'fit.body-length', 'fit.neck-length', 'fit.neck-thickness', 'fit.chest-depth', 'fit.chest-width', 'fit.belly-tuck', 'fit.topline']],
  ['fit.section.head', ['fit.head-size', 'fit.skull-width', 'fit.muzzle-length', 'fit.muzzle-depth', 'fit.ear-set']],
  ['fit.section.legs', ['fit.leg-length']],
  ['fit.section.tail', ['fit.tail-set']],
];
type PartItem = CatalogueItem & { thumbnail?: string };

export function FitPanel() {
  const loaded = useBreeds((state) => state.loaded);
  const fit = useProject((project) => project.fit);
  const parts = useProject((project) => project.parts);
  const shoulderM = useMemo(() => {
    if (!loaded) return null;
    const mesh = loaded.previewMesh;
    return measureShoulderHeightM(mesh, resolveMorphWeights(mesh.morphs.map((morph) => morph.name), fit));
  }, [loaded, fit]);
  if (!loaded) return null;
  const offered = listFitControls(loaded.breed.manifest.shapeKeys ?? []).map(({ id }) => id);
  const sections: { title?: string; ids: string[] }[] = FIT_SECTIONS.map(([title, ids]) => ({ title: t(title), ids: ids.filter((id) => offered.includes(id)) }));
  sections.push({ ids: offered.filter((id) => !FIT_SECTIONS.some(([, ids]) => ids.includes(id))) });

  return (
    <div className="stage-body">
      {sections.filter(({ ids }) => ids.length > 0).map(({ title, ids }) => (
        <div key={title ?? 'other'} className="part-row" role="group" aria-label={title}>
          {title && <p className="row-label">{title}</p>}
          {ids.map((id) => (
            <Slider key={id} ui={`fit.slider.${id}`} label={tOr(`fitControl.${id}`, id)} min={-1} max={1} step={0.05} value={fit[id] ?? 0} onChange={(value) => setFit(id, value)} />
          ))}
        </div>
      ))}
      {shoulderM !== null && (
        <p className="readout" data-ui="fit.shoulderHeight">
          <span className="label">{t('fit.shoulderHeight')}</span>
          <span className="value">{(shoulderM * CM_PER_M).toFixed(1)} {t('unit.cm')}</span>
        </p>
      )}
      {PART_ROWS.map(([kind, label]) => {
        // A part is listed when the breed has the bones it needs (spec §01 rule 4); a breed with none has no row.
        const items = listItems<PartItem>(kind, loaded.breed.manifest);
        return items.length > 0 && (
          <div key={kind} className="part-row" role="group" aria-label={t(label)} data-ui={`fit.part.${kind}`}>
            <p className="row-label">{t(label)}</p>
            <div className="part-tiles">
              <PartTile ui={`fit.part.${kind}.own`} image={undefined} name={t('fit.breedsOwn')} chosen={!parts[kind]} onPress={() => setPart(kind, null)} />
              {items.map((item) => (
                <PartTile key={item.id} ui={`fit.part.${kind}.${item.id}`} image={item.thumbnail && itemFileUrl(item, item.thumbnail)} name={itemName(item.name)} chosen={parts[kind] === itemRef(item)} onPress={() => setPart(kind, itemRef(item))} />
              ))}
            </div>
          </div>
        );
      })}
      <PhotoRows paint={false} />
    </div>
  );
}

// The Colour step's controls (spec §04B, the first two layers): base colour swatches from the catalogue, its
// lightness, and the lighter belly. With a one-material print profile it says the colours are a painting guide.
import { itemRef, listItems } from '../catalogue/shippedCatalogue';
import type { CatalogueItem } from '../catalogue/loadCatalogue';
import { useBreeds } from '../state/breedStore';
import { setBaseColour, useProject } from '../state/projectStore';
import { ColourSwatch } from '../ui/ColourSwatch';
import { Key } from '../ui/Key';
import { t } from '../ui/locale';
import { Slider } from '../ui/Slider';

type ColourItem = CatalogueItem & { hex: string };

export function ColourPanel() {
  const manifest = useBreeds((state) => state.loaded?.breed.manifest);
  const colour = useProject((project) => project.colour);
  const profile = useProject((project) => project.export.printProfile);
  if (!manifest) return null;

  return (
    <div className="stage-body">
      <p className="row-label">{t('colour.base')}</p>
      <div className="swatches">
        {listItems<ColourItem>('colour', manifest).map((item) => (
          <ColourSwatch key={item.id} ui={`colour.swatch.${item.id}`} hex={item.hex} name={item.name.en} chosen={colour.base === itemRef(item)} onPress={() => setBaseColour({ baseHex: item.hex, base: itemRef(item) })} />
        ))}
      </div>
      <div className="choices">
        <Key ui="colour.breedColour" className="choice-key" icon={colour.baseHex ? 'go' : 'done'} label={t('colour.breedColour')} pressed={!colour.baseHex} onPress={() => setBaseColour({ baseHex: null, base: null })} />
      </div>
      <Slider ui="colour.lightness" label={t('colour.lightness')} min={-1} max={1} step={0.05} value={colour.lightness} onChange={(lightness) => setBaseColour({ lightness })} />
      <label className="check">
        <input type="checkbox" data-ui="colour.lighterBelly" checked={colour.lighterBelly} onChange={(event) => setBaseColour({ lighterBelly: event.target.checked })} />
        <span>{t('colour.lighterBelly')}</span>
      </label>
      {(profile === 'resin' || profile === 'fdm') && <p className="note">{t('colour.oneMaterial')}</p>}
    </div>
  );
}

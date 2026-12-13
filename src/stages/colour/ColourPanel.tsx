// The Colour step's controls (spec §04B, DECISIONS D-COLOUR-1): the coats to start from (catalogue colours, some
// of which bring a pattern), the patterns and their colours, lightness and the lighter belly. Hand painting is
// the mode next door (PaintPanel.tsx), reached by the stage's own key. Coats and patterns are whatever the
// catalogue lists for this breed: nothing here names one.
import { itemRef, listItems } from '../../catalogue/shippedCatalogue';
import type { CatalogueItem } from '../../catalogue/loadCatalogue';
import type { Stencil } from '../../engine/colour/stencil';
import { useBreeds } from '../../state/breedStore';
import { setBaseColour, setPattern, useProject } from '../../state/projectStore';
import { ColourSwatch } from '../../ui/ColourSwatch';
import { Key } from '../../ui/Key';
import { t } from '../../ui/locale';
import { Slider } from '../../ui/Slider';

type ColourItem = CatalogueItem & { hex: string; pattern?: string; slots?: Record<string, string> };
type PatternItem = CatalogueItem & { params: Stencil };

export function ColourPanel() {
  const manifest = useBreeds((state) => state.loaded?.breed.manifest);
  const colour = useProject((project) => project.colour);
  const profile = useProject((project) => project.export.printProfile);
  if (!manifest) return null;
  const patterns = listItems<PatternItem>('pattern', manifest);
  const seed = colour.pattern?.seed ?? 1;
  // The stencil is COPIED into the project (spec §01 rule 5): a later edit of the catalogue never changes this dog.
  const wear = (item: PatternItem, colours: Record<string, string> = {}) => setPattern({ ref: itemRef(item), stencil: item.params, colours, seed });
  // A coat is its base colour and, for a coat of several colours, its pattern in its own colours. A coat whose
  // pattern this breed cannot take (bones it lacks) is still offered, as its base colour alone.
  const wearCoat = (item: ColourItem) => {
    const pattern = patterns.find((candidate) => itemRef(candidate) === item.pattern);
    setBaseColour({ baseHex: item.hex, base: itemRef(item), pattern: pattern ? { ref: itemRef(pattern), stencil: pattern.params, colours: { ...item.slots }, seed } : null });
  };

  return (
    <div className="stage-body">
      <p className="controls-note">{t('colour.paintNote')}</p>
      <p className="row-label">{t('colour.presets')}</p>
      <div className="swatches">
        {listItems<ColourItem>('colour', manifest).map((item) => (
          <ColourSwatch key={item.id} ui={`colour.swatch.${item.id}`} hex={item.hex} hex2={Object.values(item.slots ?? {})[0]} name={item.name.en} chosen={colour.base === itemRef(item)} onPress={() => wearCoat(item)} />
        ))}
      </div>
      <div className="choices">
        <Key ui="colour.breedColour" className="choice-key" icon={colour.baseHex ? 'go' : 'done'} label={t('colour.breedColour')} pressed={!colour.baseHex} onPress={() => setBaseColour({ baseHex: null, base: null })} />
      </div>

      <p className="row-label">{t('colour.patterns')}</p>
      <div className="choices">
        <Key ui="colour.pattern.none" className="choice-key" icon={colour.pattern ? 'go' : 'done'} label={t('colour.noPattern')} pressed={!colour.pattern} onPress={() => setPattern(null)} />
        {patterns.map((item) => {
          const chosen = colour.pattern?.ref === itemRef(item);
          return <Key key={item.id} ui={`colour.pattern.${item.id}`} className="choice-key" icon={chosen ? 'done' : 'go'} label={item.name.en} pressed={chosen} onPress={() => wear(item)} />;
        })}
      </div>
      {colour.pattern && (
        <>
          <p className="row-label">{t('colour.patternColours')}</p>
          {colour.pattern.stencil.slots.map((slot) => (
            <label key={slot.id} className="field-row">
              <span>{slot.name.en}</span>
              <input type="color" data-ui={`colour.slot.${slot.id}`} value={colour.pattern!.colours[slot.id] ?? slot.hex} onChange={(event) => setPattern({ ...colour.pattern!, colours: { ...colour.pattern!.colours, [slot.id]: event.target.value } })} />
            </label>
          ))}
          <div className="choices">
            <Key ui="colour.shuffle" icon="go" label={t('colour.shuffle')} onPress={() => setPattern({ ...colour.pattern!, seed: seed + 1 })} />
          </div>
        </>
      )}

      <Slider ui="colour.lightness" label={t('colour.lightness')} min={-1} max={1} step={0.05} value={colour.lightness} onChange={(lightness) => setBaseColour({ lightness })} />
      <label className="check">
        <input type="checkbox" data-ui="colour.lighterBelly" checked={colour.lighterBelly} onChange={(event) => setBaseColour({ lighterBelly: event.target.checked })} />
        <span>{t('colour.lighterBelly')}</span>
      </label>
      {(profile === 'resin' || profile === 'fdm') && <p className="note">{t('colour.oneMaterial')}</p>}
    </div>
  );
}

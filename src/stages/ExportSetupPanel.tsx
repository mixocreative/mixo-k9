// The Export step's controls (`export.setup`): how the dog will be printed, the file kind, and the size, as a
// target height in mm or a scale 1:N. The Export key itself is the view's primary, drawn by the shell.
import type { ExportFormat, PrintProfile } from '../contracts/exportSnapshot';
import { DEFAULT_TARGET_HEIGHT_MM } from '../engine/limits';
import { setExportSettings, useProject } from '../state/projectStore';
import { Key } from '../ui/Key';
import { t, type StringKey } from '../ui/locale';

// Choosing Full colour moves the file kind off STL, which cannot hold colour (below); the person can still choose STL after, for the shape alone.
const PROFILES: [PrintProfile, StringKey][] = [['resin', 'profile.resin'], ['fdm', 'profile.fdm'], ['fullColour', 'profile.fullColour']];
const FORMATS: [ExportFormat, StringKey][] = [['stl', 'format.stl'], ['3mf', 'format.3mf'], ['glb', 'format.glb']];
/** The scale a person is offered first when they switch from a height to a ratio. */
const DEFAULT_RATIO = 10;

export function ExportSetupPanel() {
  const settings = useProject((project) => project.export);
  const { size } = settings;
  const byRatio = size.kind === 'ratio';
  const amount = byRatio ? size.oneTo : size.mm;
  const setAmount = (value: number) => setExportSettings({ size: byRatio ? { kind: 'ratio', oneTo: value } : { kind: 'target', dimension: 'height', mm: value } });

  return (
    <div className="stage-body">
      <p className="row-label">{t('export.printWith')}</p>
      <div className="choices">
        {PROFILES.map(([profile, label]) => (
          <Key key={profile} ui={`export.setup.profile.${profile}`} className="choice-key" icon={settings.printProfile === profile ? 'done' : 'go'} label={t(label)} pressed={settings.printProfile === profile} onPress={() => setExportSettings(profile === 'fullColour' && settings.format === 'stl' ? { printProfile: profile, format: '3mf' } : { printProfile: profile })} />
        ))}
      </div>
      {settings.printProfile === 'fullColour' && <p className="note">{t('export.fullColourNote')}</p>}

      <p className="row-label">{t('export.format')}</p>
      <div className="choices">
        {FORMATS.map(([format, label]) => (
          <Key key={format} ui={`export.setup.format.${format}`} className="choice-key" icon={settings.format === format ? 'done' : 'go'} label={t(label)} pressed={settings.format === format} onPress={() => setExportSettings({ format })} />
        ))}
      </div>

      <p className="row-label">{t('export.size')}</p>
      <div className="choices">
        <Key ui="export.setup.sizeKind.height" className="choice-key" icon={byRatio ? 'go' : 'done'} label={t('size.height')} pressed={!byRatio} onPress={() => setExportSettings({ size: { kind: 'target', dimension: 'height', mm: DEFAULT_TARGET_HEIGHT_MM } })} />
        <Key ui="export.setup.sizeKind.ratio" className="choice-key" icon={byRatio ? 'done' : 'go'} label={t('size.ratio')} pressed={byRatio} onPress={() => setExportSettings({ size: { kind: 'ratio', oneTo: DEFAULT_RATIO } })} />
      </div>
      <label className="field-row">
        <span>{byRatio ? t('size.oneTo') : t('size.height')}</span>
        <span className="number">
          {/* An empty or zero field is passed on as it is: the export then says the size cannot be made, rather
              than this field guessing a number the person did not type. */}
          <input type="number" data-ui="export.setup.size" min={1} step={1} value={amount || ''} onChange={(event) => setAmount(Number(event.target.value))} />
          {!byRatio && <small>{t('unit.mm')}</small>}
        </span>
      </label>
    </div>
  );
}

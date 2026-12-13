// The Paint mode's controls (`colour.paint`, DECISIONS D-COLOUR-1): Paint or Look, the brush, eraser and
// eyedropper, the brush colour and the recent ones, size and soft edge, both sides at once, Undo, Redo and
// Clear, and the four views. The strokes themselves are made by src/render/syncCoat.ts from the state set here.
// Rows are ordered by how often they are pressed: on a phone the sheet shows the first three and scrolls.
import { BRUSH_MAX_CM, BRUSH_MIN_CM } from '../../engine/limits';
import { useBreeds } from '../../state/breedStore';
import { commitPaint, redoPaint, setBrush, undoPaint, usePaint, type PaintTool } from '../../state/paintStore';
import { useProject } from '../../state/projectStore';
import { askView, showPhoto, type ViewName } from '../../state/sessionStore';
import { ColourSwatch } from '../../ui/ColourSwatch';
import { Key } from '../../ui/Key';
import { t, type StringKey } from '../../ui/locale';
import { Slider } from '../../ui/Slider';
import { PhotoRows } from '../photos/PhotoRows';

const TOOLS: [PaintTool, StringKey][] = [['brush', 'paint.brush'], ['eraser', 'paint.eraser'], ['pick', 'paint.pick']];
const VIEWS: [ViewName, StringKey][] = [['front', 'view.front'], ['side', 'view.side'], ['back', 'view.back'], ['top', 'view.top']];

export function PaintPanel() {
  const paint = usePaint();
  const ready = useBreeds((state) => state.loaded?.detail != null);
  const painted = useProject((project) => project.colour.paint !== null);
  const touch = typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches;

  return (
    <div className="stage-body">
      {!ready && <p className="note" data-ui="colour.paint.loading">{t('paint.loading')}</p>}
      {paint.moved && <p className="note" data-ui="colour.paint.moved">{t('paint.moved')}</p>}
      <div className="choices one-row">
        <Key ui="colour.paint.mode.paint" className="choice-key" icon={paint.look ? 'go' : 'done'} label={t('paint.paint')} pressed={!paint.look} onPress={() => setBrush({ look: false })} />
        <Key ui="colour.paint.mode.look" className="choice-key" icon={paint.look ? 'done' : 'go'} label={t('paint.look')} pressed={paint.look} onPress={() => setBrush({ look: true })} />
        {TOOLS.map(([tool, label]) => (
          <Key key={tool} ui={`colour.paint.tool.${tool}`} className="choice-key" icon={paint.tool === tool ? 'done' : 'go'} label={t(label)} pressed={paint.tool === tool} onPress={() => setBrush({ tool, look: false })} />
        ))}
      </div>
      <div className="swatches" aria-label={t('paint.recent')}>
        <input type="color" className="colour-well" data-ui="colour.paint.colour" aria-label={t('paint.colour')} title={t('paint.colour')} value={paint.colour} onChange={(event) => setBrush({ colour: event.target.value, tool: 'brush' })} />
        {paint.recent.map((hex, place) => (
          <ColourSwatch key={hex} ui={`colour.paint.recent.${place}`} hex={hex} name={hex} chosen={hex === paint.colour} onPress={() => setBrush({ colour: hex, tool: 'brush' })} />
        ))}
      </div>
      <Slider ui="colour.paint.size" label={t('paint.size')} min={BRUSH_MIN_CM} max={BRUSH_MAX_CM} step={0.1} digits={1} value={paint.sizeCm} onChange={(sizeCm) => setBrush({ sizeCm })} />
      <div className="choices one-row">
        <Key ui="colour.paint.undo" icon="go" label={t('paint.undo')} onPress={undoPaint} />
        <Key ui="colour.paint.redo" icon="go" label={t('paint.redo')} onPress={redoPaint} />
        {painted && <Key ui="colour.paint.clear" icon="close" label={t('paint.clear')} onPress={() => commitPaint(null)} />}
      </div>
      <Slider ui="colour.paint.softness" label={t('paint.softness')} min={0} max={1} step={0.05} value={paint.softness} onChange={(softness) => setBrush({ softness })} />
      <label className="check">
        <input type="checkbox" data-ui="colour.paint.symmetry" checked={paint.symmetry} onChange={(event) => setBrush({ symmetry: event.target.checked })} />
        <span>{t('paint.symmetry')}</span>
      </label>
      <p className="row-label">{t('paint.view')}</p>
      <div className="choices one-row">
        {VIEWS.map(([view, label]) => <Key key={view} ui={`colour.paint.view.${view}`} icon="go" label={t(label)} onPress={() => { showPhoto(null); askView(view); }} />)}
      </div>
      <PhotoRows paint />
      <p className="controls-note">{t(touch ? 'paint.hintTouch' : 'paint.hintMouse')}</p>
    </div>
  );
}

// The Pose step's controls: the body presets the breed can take (catalogue items), and the four sliders (head
// turn, tail, ears, jaw). A preset or slider whose bones the breed lacks is not listed (spec §01 rule 4).
import { itemRef, listItems } from '../catalogue/shippedCatalogue';
import type { CatalogueItem } from '../catalogue/loadCatalogue';
import type { PoseDocument } from '../engine/pose/composePose';
import { RIG_CONTROLS } from '../engine/pose/rigControls';
import { useBreeds } from '../state/breedStore';
import { applyPreset, setControl, useProject } from '../state/projectStore';
import { Key } from '../ui/Key';
import { t, tOr } from '../ui/locale';
import { Slider } from '../ui/Slider';

type PoseItem = CatalogueItem & { pose: PoseDocument };

export function PosePanel() {
  const manifest = useBreeds((state) => state.loaded?.breed.manifest);
  const pose = useProject((project) => project.pose);
  if (!manifest) return null;
  const bones = Object.keys(manifest.boneMap ?? {});
  const applied = pose?.layers?.[0];

  return (
    <div className="stage-body">
      <p className="row-label">{t('pose.presets')}</p>
      <div className="choices">
        {listItems<PoseItem>('pose', manifest).map((item) => (
          <Key key={item.id} ui={`pose.preset.${item.id}`} className="choice-key" icon={applied === itemRef(item) ? 'done' : 'go'} label={item.name.en} pressed={applied === itemRef(item)} onPress={() => applyPreset(itemRef(item), item.pose)} />
        ))}
      </div>
      {Object.entries(RIG_CONTROLS)
        .filter(([, control]) => control.turns.every((turn) => bones.includes(turn.bone)))
        .map(([id, control]) => (
          <Slider key={id} ui={`pose.control.${id}`} label={tOr(`control.${id}`, id)} min={control.min} max={control.max} step={0.05} value={pose?.controls?.[id] ?? 0} onChange={(value) => setControl(id, value)} />
        ))}
    </div>
  );
}

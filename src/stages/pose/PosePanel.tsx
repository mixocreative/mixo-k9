// The Pose step's controls: the body presets the breed can take (catalogue items), and the four sliders (head
// turn, tail, ears, jaw). A preset or slider whose bones the breed lacks is not listed (spec §01 rule 4).
import { itemFileUrl, itemRef, listItems } from '../../catalogue/shippedCatalogue';
import type { CatalogueItem } from '../../catalogue/loadCatalogue';
import type { PoseDocument } from '../../engine/pose/composePose';
import { RIG_CONTROLS } from '../../engine/pose/rigControls';
import { useBreeds } from '../../state/breedStore';
import { applyPreset, setControl, useProject } from '../../state/projectStore';
import { itemName, t, tOr } from '../../ui/locale';
import { PartTile } from '../../ui/PartTile';
import { Slider } from '../../ui/Slider';

// groundContact.freeStanding false = tips over without a print base or support (written by blender/poses/make_poses.py).
type PoseItem = CatalogueItem & { pose: PoseDocument; thumbnail?: string; groundContact?: { freeStanding: boolean } };

export function PosePanel() {
  const manifest = useBreeds((state) => state.loaded?.breed.manifest);
  const pose = useProject((project) => project.pose);
  if (!manifest) return null;
  const bones = Object.keys(manifest.boneMap ?? {});
  const applied = pose?.layers?.[0];
  const poses = listItems<PoseItem>('pose', manifest);
  const needsBase = poses.some((item) => applied === itemRef(item) && item.groundContact?.freeStanding === false);

  return (
    <div className="stage-body">
      <p className="row-label">{t('pose.presets')}</p>
      <div className="part-tiles">
        {poses.map((item) => (
          <PartTile key={item.id} ui={`pose.preset.${item.id}`} image={item.thumbnail && itemFileUrl(item, item.thumbnail)} picture="whole" name={itemName(item.name)} chosen={applied === itemRef(item)} onPress={() => applyPreset(itemRef(item), item.pose)} />
        ))}
      </div>
      {needsBase && <p className="row-note" data-ui="pose.needsBase">{t('pose.needsBase')}</p>}
      {Object.entries(RIG_CONTROLS)
        .filter(([, control]) => control.turns.every((turn) => bones.includes(turn.bone)))
        .map(([id, control]) => (
          <Slider key={id} ui={`pose.control.${id}`} label={tOr(`control.${id}`, id)} min={control.min} max={control.max} step={0.05} value={pose?.controls?.[id] ?? 0} onChange={(value) => setControl(id, value)} />
        ))}
    </div>
  );
}

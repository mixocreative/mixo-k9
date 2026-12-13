// The Pose step's controls: the body presets the breed can take (catalogue items), the project's own saved
// poses, and the four sliders (head turn, tail, ears, jaw). A preset or slider whose bones the breed lacks is
// not listed (spec §01 rule 4). Posing by hand is the step's two modes, drawn by PoseToolsPanel.tsx; their keys
// are the shell's (`pose.go.pose.rotate`, `pose.go.pose.drag`).
import { itemFileUrl, itemRef, listItems } from '../../catalogue/shippedCatalogue';
import type { CatalogueItem } from '../../catalogue/loadCatalogue';
import type { PoseDocument } from '../../engine/pose/composePose';
import { hasEdits } from '../../engine/pose/editPose';
import { RIG_CONTROLS } from '../../engine/pose/rigControls';
import { useBreeds } from '../../state/breedStore';
import { redoPose, undoPose, usePoseTool } from '../../state/poseStore';
import { applyPreset, removeMyPose, saveMyPose, setControl, setPose, useProject } from '../../state/projectStore';
import { Key } from '../../ui/Key';
import { itemName, t, tOr } from '../../ui/locale';
import { PartTile } from '../../ui/PartTile';
import { Slider } from '../../ui/Slider';

// groundContact.freeStanding false = tips over without a print base or support (written by blender/poses/make_poses.py).
type PoseItem = CatalogueItem & { pose: PoseDocument; thumbnail?: string; groundContact?: { freeStanding: boolean } };

export function PosePanel() {
  const manifest = useBreeds((state) => state.loaded?.breed.manifest);
  const pose = useProject((project) => project.pose);
  const myPoses = useProject((project) => project.myPoses);
  const tipped = usePoseTool((tool) => tool.stands === false);
  const steps = usePoseTool((tool) => tool.undo.length + tool.redo.length > 0);
  if (!manifest) return null;
  const bones = Object.keys(manifest.boneMap ?? {});
  const edited = hasEdits(pose);
  const applied = pose?.layers?.[0];
  const poses = listItems<PoseItem>('pose', manifest);
  // The catalogue's note speaks for a preset as it came; once the dog is posed by hand the engine's own check does.
  const needsBase = tipped || (!edited && poses.some((item) => applied === itemRef(item) && item.groundContact?.freeStanding === false));

  return (
    <div className="stage-body">
      <p className="row-label">{t('pose.presets')}</p>
      <div className="part-tiles">
        {poses.map((item) => (
          <PartTile key={item.id} ui={`pose.preset.${item.id}`} image={item.thumbnail && itemFileUrl(item, item.thumbnail)} picture="whole" name={itemName(item.name)} chosen={applied === itemRef(item) && !edited} onPress={() => applyPreset(itemRef(item), item.pose)} />
        ))}
      </div>
      {needsBase && <p className="row-note" data-ui="pose.needsBase">{t(tipped ? 'pose.tips' : 'pose.needsBase')}</p>}
      {edited && <p className="row-note" data-ui="pose.edited">{t('pose.edited')}</p>}
      <div className="choices one-row">
        {pose && <Key ui="pose.saveMine" icon="done" label={t('pose.saveMine')} onPress={() => saveMyPose(`${t('pose.mine')} ${myPoses.length + 1}`)} />}
        {steps && <Key ui="pose.undo" icon="go" label={t('paint.undo')} onPress={undoPose} />}
        {steps && <Key ui="pose.redo" icon="go" label={t('paint.redo')} onPress={redoPose} />}
      </div>
      {myPoses.length > 0 && (
        <>
          <p className="row-label">{t('pose.myPoses')}</p>
          {myPoses.map((mine, index) => (
            <div className="choices one-row" key={index}>
              {/* The name is the person's own text: shown as text, never as markup. */}
              <Key ui={`pose.mine.${index}`} className="choice-key" icon={pose === mine.pose ? 'done' : 'go'} label={mine.name} pressed={pose === mine.pose} onPress={() => setPose(mine.pose)} />
              <Key ui={`pose.mine.${index}.remove`} icon="close" label={t('pose.removeMine')} onPress={() => removeMyPose(index)} />
            </div>
          ))}
        </>
      )}
      {Object.entries(RIG_CONTROLS)
        .filter(([, control]) => control.turns.every((turn) => bones.includes(turn.bone)))
        .map(([id, control]) => (
          <Slider key={id} ui={`pose.control.${id}`} label={tOr(`control.${id}`, id)} min={control.min} max={control.max} step={0.05} value={pose?.controls?.[id] ?? 0} onChange={(value) => setControl(id, value)} />
        ))}
    </div>
  );
}

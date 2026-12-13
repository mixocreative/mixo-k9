// The controls of the two posing modes (DECISIONS D-POSE-1). Rotate joints (`pose.rotate`): the selected
// joint's name, its Twist, Reset joint. Drag paws (`pose.drag`): a Lock key per paw. Both: Mirror, Reset all,
// Undo, Redo, the four views, and what the last drag ran into (a joint at its stop, a place out of reach).
// The drags themselves are made by src/render/syncPose.ts; the panel only calls commands of src/state/poseStore.ts.
// Rows are ordered by how often they are pressed: on a phone the dock shows the first and scrolls.
import { hasEdits, isLocked, readTwistDeg } from '../../engine/pose/editPose';
import { RIG_CHAINS, RIG_JOINTS, sideOf, type Side } from '../../engine/pose/rigJoints';
import { useBreeds } from '../../state/breedStore';
import { mirrorSide, poseSkeleton, redoPose, resetAllEdits, resetSelected, toggleLock, twistSelected, undoPose, usePoseTool } from '../../state/poseStore';
import { useProject } from '../../state/projectStore';
import { askView, type ViewName } from '../../state/sessionStore';
import { Key } from '../../ui/Key';
import { t, tOr, type StringKey } from '../../ui/locale';
import { Slider } from '../../ui/Slider';

const VIEWS: [ViewName, StringKey][] = [['front', 'view.front'], ['side', 'view.side'], ['back', 'view.back'], ['top', 'view.top']];
const SIDES: [Side, StringKey][] = [['L', 'pose.mirrorLeft'], ['R', 'pose.mirrorRight']];
/** The twist a hand can give a joint about its own length, degrees either way. */
const TWIST_MAX_DEG = 90;

/** A bone or chain id as words: "Knee, left", "Tail 3", "Front paw, right". The words are by the id without its side and number. */
function nameOf(id: string): string {
  const side = sideOf(id);
  const [base, number] = (side ? id.slice(0, -2) : id).split(/\.(?=\d+$)/);
  const word = tOr(`joint.${base}`, base);
  return `${word}${number ? ` ${Number(number)}` : ''}${side ? `, ${t(side === 'L' ? 'pose.left' : 'pose.right')}` : ''}`;
}

function PoseToolsPanel({ mode }: { mode: 'pose.rotate' | 'pose.drag' }) {
  const ready = useBreeds((state) => state.loaded != null);
  const pose = useProject((project) => project.pose);
  const { selected, stop, missed, stands } = usePoseTool();
  const skeleton = ready ? poseSkeleton() : null;
  const touch = typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches;
  const joint = mode === 'pose.rotate' && selected && RIG_JOINTS[selected] ? selected : null;
  const paws = Object.entries(RIG_CHAINS).filter(([, chain]) => chain.lockable && skeleton?.names.includes(chain.tip));

  return (
    <div className="stage-body">
      {mode === 'pose.rotate' ? (
        <>
          <p className="row-label" data-ui="pose.rotate.selected">{joint ? nameOf(joint) : t('pose.pickJoint')}</p>
          {joint && skeleton && (
            <Slider ui="pose.rotate.twist" label={t('pose.twist')} min={-TWIST_MAX_DEG} max={TWIST_MAX_DEG} step={1} digits={0} value={Math.max(-TWIST_MAX_DEG, Math.min(TWIST_MAX_DEG, readTwistDeg(skeleton, pose, joint)))} onChange={twistSelected} />
          )}
          {stop && <p className="note" data-ui="pose.rotate.stop">{t('pose.atStop')}</p>}
        </>
      ) : (
        <>
          <div className="choices one-row">
            {paws.map(([chainId]) => (
              <Key key={chainId} ui={`pose.drag.lock.${chainId}`} className="choice-key" icon={isLocked(pose, chainId) ? 'done' : 'go'} label={`${t('pose.lock')} ${nameOf(chainId)}`} pressed={isLocked(pose, chainId)} onPress={() => toggleLock(chainId)} />
            ))}
          </div>
          {missed.length > 0 && <p className="note" data-ui="pose.drag.missed">{t('pose.missed')}</p>}
        </>
      )}
      <div className="choices one-row">
        <Key ui={`${mode}.undo`} icon="go" label={t('paint.undo')} onPress={undoPose} />
        <Key ui={`${mode}.redo`} icon="go" label={t('paint.redo')} onPress={redoPose} />
        {joint && <Key ui="pose.rotate.resetJoint" icon="close" label={t('pose.resetJoint')} onPress={resetSelected} />}
        {hasEdits(pose) && <Key ui={`${mode}.resetAll`} icon="close" label={t('pose.resetAll')} onPress={resetAllEdits} />}
      </div>
      <div className="choices one-row">
        {SIDES.map(([side, label]) => <Key key={side} ui={`${mode}.mirror.${side}`} icon="go" label={t(label)} onPress={() => mirrorSide(side)} />)}
      </div>
      {stands === false && <p className="note" data-ui={`${mode}.tips`}>{t('pose.tips')}</p>}
      <p className="row-label">{t('paint.view')}</p>
      <div className="choices one-row">
        {VIEWS.map(([view, label]) => <Key key={view} ui={`${mode}.view.${view}`} icon="go" label={t(label)} onPress={() => askView(view)} />)}
      </div>
      <p className="controls-note">{t(mode === 'pose.rotate' ? (touch ? 'pose.rotateHintTouch' : 'pose.rotateHintMouse') : touch ? 'pose.dragHintTouch' : 'pose.dragHintMouse')}</p>
    </div>
  );
}

export const RotateJointsPanel = () => <PoseToolsPanel mode="pose.rotate" />;
export const DragPawsPanel = () => <PoseToolsPanel mode="pose.drag" />;

// The running export (`export.running`): which step the worker is on, as a word and a plain bar. Cancel is the
// stage's way out, drawn by the shell; leaving this stage terminates the worker (src/state/exportJob.ts).
import { useExportJob } from '../state/exportJob';
import { t } from '../ui/locale';

export function ExportRunningPanel() {
  const phase = useExportJob((job) => job.phase);
  const fraction = useExportJob((job) => job.fraction);
  return (
    <div className="stage-body" role="status">
      <p data-ui="export.running.phase">{t(`phase.${phase ?? 'read'}`)}</p>
      <progress value={fraction} max={1} />
    </div>
  );
}

// The export result (`export.result`): Printable or Failed as a word beside a status dot, why and what to do
// when Failed, the size made, the grid a folded dog was rebuilt at, and the Download key. The label is the report's (decideExportLabel, D-LABEL-1):
// nothing here decides it. A Failed export offers no file: it is not a solid.
import { useExportJob } from '../state/exportJob';
import { downloadFile } from '../ui/downloadFile';
import { Key } from '../ui/Key';
import { t, tOr } from '../ui/locale';

export function ExportResultPanel() {
  const result = useExportJob((job) => job.result);
  if (!result) return null;
  const { report, file, errorCode } = result;
  const printable = report?.label === 'printable';
  // Why it failed: each failing solid check, or the code of a job that made no file. Each sentence says what to do.
  const reasons = errorCode ? [tOr(`error.${errorCode}`, errorCode)] : (report?.failing ?? []).map((code) => tOr(`solid.${code}`, code));

  return (
    <div className="stage-body">
      <p className="result-label" data-ui="export.result.label" data-label={printable ? 'printable' : 'failed'}>
        <span className="led" data-state={printable ? 'ready' : 'failed'} />
        <span>{t(printable ? 'result.printable' : 'result.failed')}</span>
      </p>
      <p className="controls-note">{t(printable ? 'result.printableLine' : 'result.failedLine')}</p>
      {reasons.length > 0 && (
        <ul className="result-reasons" data-ui="export.result.reasons">
          {reasons.map((reason) => <li key={reason}>{reason}</li>)}
        </ul>
      )}
      {(report?.warnings.length ?? 0) > 0 && (
        // Warnings ride beside either label and never change it (D-LABEL-1).
        <ul className="result-reasons" data-ui="export.result.warnings">
          {report!.warnings.map((code) => <li key={code}>{tOr(`warn.${code}`, code)}</li>)}
        </ul>
      )}
      {report && (
        <p className="readout" data-ui="export.result.size">
          <span className="label">{t('result.size')}</span>
          <span className="value">{report.sizeMm.map((mm) => mm.toFixed(1)).join(' × ')} {t('unit.mm')}</span>
        </p>
      )}
      {report && (
        <p className="readout" data-ui="export.result.coloured" data-coloured={report.coloured}>
          <span className="label">{t('result.coloured')}</span>
          <span className="value">{t(report.coloured ? 'result.colouredYes' : 'result.colouredNo')}</span>
        </p>
      )}
      {report?.rebuiltVoxelMm != null && (
        <>
          <p className="readout" data-ui="export.result.rebuilt">
            <span className="label">{t('result.rebuilt')}</span>
            <span className="value">{report.rebuiltVoxelMm.toFixed(2)} {t('unit.mm')}</span>
          </p>
          <p className="controls-note">{t('result.rebuiltNote')}</p>
        </>
      )}
      {printable && file && (
        <div className="choices">
          <Key ui="export.result.download" icon="export" label={t('key.download')} onPress={() => downloadFile(file.path, file.bytes, file.mediaType)} />
        </div>
      )}
    </div>
  );
}

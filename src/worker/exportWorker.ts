// The export worker: runs one export job off the page's thread (spec §07, §08A). One job per worker; the page
// makes a fresh worker for each export and terminates it to cancel (D-CANCEL-1), so there is no cancel message
// and no state to clean up here.
import { readBreedMesh } from '../assets/readBreedMesh';
import { EXPORT_PROTOCOL_VERSION, type ExportPhase, type ExportWorkerEvent, type ToExportWorker } from '../contracts/exportProtocol';
import { runExportPipeline } from '../engine/export/runExportPipeline';

const PHASES: ExportPhase[] = ['read', 'shape', 'write', 'check'];

async function sha256Hex(bytes: ArrayBuffer): Promise<string> {
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (byte) => byte.toString(16).padStart(2, '0')).join('');
}

self.onmessage = async ({ data }: MessageEvent<ToExportWorker>) => {
  const { jobId, snapshot } = data;
  const post = (message: ExportWorkerEvent, transfer: Transferable[] = []) =>
    self.postMessage({ protocolVersion: EXPORT_PROTOCOL_VERSION, jobId, ...message }, { transfer });
  const progress = (phase: ExportPhase) => post({ type: 'progress', phase, fraction: PHASES.indexOf(phase) / PHASES.length });

  try {
    if (data.protocolVersion !== EXPORT_PROTOCOL_VERSION) throw new Error(`protocol ${data.protocolVersion}, this worker speaks ${EXPORT_PROTOCOL_VERSION}`);
    progress('read');
    const mesh = await readBreedMesh(snapshot.detailGlb);
    const output = runExportPipeline(mesh, snapshot, progress);
    const file = { path: `mixok9-${snapshot.breed.id}.${output.extension}`, mediaType: output.mediaType, sha256: await sha256Hex(output.bytes), bytes: output.bytes };
    post({ type: 'done', files: [file], report: output.report }, [output.bytes]);
  } catch (error) {
    // resolvePrintScale throws RangeError for a size that cannot be met; anything else is a bug in the pipeline.
    post({ type: 'failed', code: error instanceof RangeError ? 'EXPORT-SIZE' : 'EXPORT-ERROR', detail: String(error) });
  }
};

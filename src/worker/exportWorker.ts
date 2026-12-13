// The export worker: runs one export job off the page's thread (spec §07, §08A). One job per worker; the page
// makes a fresh worker for each export and terminates it to cancel (D-CANCEL-1), so there is no cancel message
// and no state to clean up here.
import { readBreedMesh } from '../assets/readBreedMesh';
import { EXPORT_PROTOCOL_VERSION, type ExportPhase, type ExportWorkerEvent, type ToExportWorker } from '../contracts/exportProtocol';
import manifoldWasmUrl from 'manifold-3d/manifold.wasm?url';
import { setManifoldWasmUrl } from '../engine/export/loadManifold';
import { runExportPipeline } from '../engine/export/runExportPipeline';
import { SDF_MAX_VOXELS_DESKTOP, SDF_MAX_VOXELS_PHONE } from '../engine/limits';

const PHASES: ExportPhase[] = ['read', 'shape', 'write', 'check', 'rebuild', 'colour'];

// Trap: without this the Manifold loader asks for manifold.wasm beside this worker's chunk, where the build
// never puts it; the rebuild of a sitting dog would fail in the browser and pass in every Node test.
setManifoldWasmUrl(manifoldWasmUrl);

// shortcut: a phone is told by its user agent. An iPad that says it is a Mac gets the desktop budget; replace
// with the device classes of BUILD-PLAN P2 and P5 when they are measured.
const maxVoxels = /Android|iPhone|iPad|Mobile/.test(navigator.userAgent) ? SDF_MAX_VOXELS_PHONE : SDF_MAX_VOXELS_DESKTOP;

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
    const parts = await Promise.all(snapshot.parts.map(async (part) => ({ mesh: await readBreedMesh(part.glb), sides: part.sides })));
    const output = await runExportPipeline(mesh, snapshot, progress, maxVoxels, parts);
    const file = { path: `mixok9-${snapshot.breed.id}.${output.extension}`, mediaType: output.mediaType, sha256: await sha256Hex(output.bytes), bytes: output.bytes };
    post({ type: 'done', files: [file], report: output.report }, [output.bytes]);
  } catch (error) {
    // resolvePrintScale throws RangeError for a size that cannot be met; anything else is a bug in the pipeline.
    post({ type: 'failed', code: error instanceof RangeError ? 'EXPORT-SIZE' : 'EXPORT-ERROR', detail: String(error) });
  }
};

// Runs the export job (spec §07, §08A): freezes the snapshot, starts a worker, follows its messages, and moves
// the app to the result. Owns the job's state: progress while it runs, the result after (spec §11 "State
// ownership": export job and snapshot; reset by cancel, done or failure).
//
// The job follows the stage, not the other way round: entering `export.running` starts it and leaving that
// stage any other way than by the job's own move (Cancel) terminates the worker. So the shell's keys stay
// plain moves and no key can leave a worker running behind a screen that has moved on.
import { create } from 'zustand';
import { fetchPackageFile } from '../assets/loadBreedPackage';
import { EXPORT_PROTOCOL_VERSION, type ExportFile, type ExportPhase, type ExportReport, type FromExportWorker, type ToExportWorker } from '../contracts/exportProtocol';
import type { ExportSnapshot } from '../contracts/exportSnapshot';
import { resolveMorphWeights } from '../engine/fit/applyFit';
import { goTo } from '../stages/goTo';
import { APP_VERSION } from './appVersion';
import { DETAIL_FILE, useBreeds } from './breedStore';
import { loadChosenParts } from './chosenParts';
import { useProject } from './projectStore';
import { useSession } from './sessionStore';

export interface ExportResult {
  /** The checked file and its report, or the code of a job that produced none. */
  report: ExportReport | null;
  file: ExportFile | null;
  errorCode: 'EXPORT-SIZE' | 'EXPORT-ERROR' | 'EXPORT-LOAD' | null;
}

export interface ExportJobState {
  phase: ExportPhase | null;
  fraction: number;
  result: ExportResult | null;
}

export const useExportJob = create<ExportJobState>(() => ({ phase: null, fraction: 0, result: null }));

let worker: Worker | null = null;
let jobId = 0;

function endJob(result: ExportResult): void {
  worker?.terminate();
  worker = null;
  useExportJob.setState({ phase: null, fraction: 0, result });
  const printable = result.report?.label === 'printable';
  goTo('export.result', printable ? 'exportDone' : 'exportFailed');
}

/**
 * Freezes the project into a snapshot (spec §07 step 1). Fetches the detail mesh (hash-checked; the browser's
 * cache answers after the first export). Rejects if no breed is loaded or the mesh cannot be fetched.
 */
async function buildExportSnapshot(): Promise<ExportSnapshot> {
  const project = useProject.getState();
  const loaded = useBreeds.getState().loaded;
  if (!loaded) throw new Error('no breed is loaded');
  const names = loaded.breed.manifest.shapeKeys ?? [];
  const weights = resolveMorphWeights(names, project.fit);
  return {
    appVersion: APP_VERSION,
    breed: { id: loaded.breed.id, assetRevision: loaded.breed.assetRevision, topologyRevision: loaded.breed.manifest.topologyRevision },
    // structuredClone: the snapshot must not share objects with the store, or it would not be a snapshot.
    fit: structuredClone(project.fit),
    morphWeights: Object.fromEntries(names.map((name, i) => [name, weights[i]])),
    parts: (await loadChosenParts(project.parts)).map(({ ref, sides, glb }) => ({ ref, sides, glb })),
    pose: structuredClone(project.pose),
    // The paint layer is never changed in place (a stroke commits a new one), so it is shared, not copied.
    colour: { ...project.colour },
    export: structuredClone(project.export),
    detailGlb: await fetchPackageFile(loaded.breed, DETAIL_FILE),
  };
}

async function startJob(): Promise<void> {
  const mine = ++jobId;
  useExportJob.setState({ phase: 'read', fraction: 0, result: null });
  let snapshot: ExportSnapshot;
  try {
    snapshot = await buildExportSnapshot();
  } catch (error) {
    console.error('[export]', error);
    if (mine === jobId) endJob({ report: null, file: null, errorCode: 'EXPORT-LOAD' });
    return;
  }
  if (mine !== jobId) return; // cancelled while the mesh was fetched

  worker = new Worker(new URL('../worker/exportWorker.ts', import.meta.url), { type: 'module' });
  worker.onmessage = ({ data }: MessageEvent<FromExportWorker>) => {
    // Messages from a job that was cancelled or replaced are ignored (spec §08A).
    if (data.jobId !== mine || mine !== jobId) return;
    if (data.type === 'progress') useExportJob.setState({ phase: data.phase, fraction: data.fraction });
    else if (data.type === 'done') endJob({ report: data.report, file: data.files[0], errorCode: null });
    else endJob({ report: null, file: null, errorCode: data.code });
  };
  worker.onerror = (event) => {
    console.error('[export]', event.message);
    if (mine === jobId) endJob({ report: null, file: null, errorCode: 'EXPORT-ERROR' });
  };
  const start: ToExportWorker = { protocolVersion: EXPORT_PROTOCOL_VERSION, jobId: mine, type: 'start', snapshot };
  worker.postMessage(start, [snapshot.detailGlb]);
}

/** Cancel (D-CANCEL-1): terminate the worker; the next export gets a fresh one. Nothing of the project changes. */
function cancelJob(): void {
  jobId++;
  worker?.terminate();
  worker = null;
  useExportJob.setState({ phase: null, fraction: 0 });
}

/** Call once at startup: ties the job to the `export.running` stage. */
export function followExportStage(): void {
  useSession.subscribe((session, before) => {
    if (session.stage === before.stage) return;
    if (session.stage === 'export.running') void startJob();
    else if (before.stage === 'export.running' && useExportJob.getState().phase !== null) cancelJob();
  });
}

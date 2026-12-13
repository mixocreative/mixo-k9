// ExportSnapshot (spec §08A, §07 step 1): everything that shapes the print, frozen when Export is pressed and
// handed to the worker. The worker reads nothing else, so an edit made while it runs cannot change the file.
import type { Coat } from '../engine/colour/composeCoat';
import type { PrintSize } from '../engine/export/scale';
import type { PoseDocument } from '../engine/pose/composePose';

/** How the dog will be printed. On screen: Resin, Filament (FDM), Full colour. */
export type PrintProfile = 'resin' | 'fdm' | 'fullColour';
/** STL is shape only. 3MF and GLB also carry the coat's colours when the profile is Full colour. */
export type ExportFormat = 'stl' | '3mf' | 'glb';

export interface ExportSettings {
  /** null until the person picks one (spec §04A: nothing chosen on first run). */
  printProfile: PrintProfile | null;
  format: ExportFormat;
  size: PrintSize;
}

export interface ExportSnapshot {
  appVersion: string;
  /** `topologyRevision` is the key of the coat's paint (engine/colour/paintLayer.ts). */
  breed: { id: string; assetRevision: string; topologyRevision: string };
  /** The fit as the person set it (slider values by control id) and as resolved (weight by shape key name). */
  fit: Record<string, number>;
  morphWeights: Record<string, number>;
  /**
   * The swapped ear and tail parts (D-PARTS-1): each one's reference, the sides it goes on (the item's `sides`)
   * and the bytes of its solid. Copied to the worker, not transferred: they are small and the page keeps them.
   */
  parts: { ref: string; sides: string[]; glb: ArrayBuffer }[];
  pose: PoseDocument | null;
  colour: Coat;
  export: ExportSettings;
  /**
   * The verified bytes of the package's detail mesh. Trap: transferred to the worker, not copied, so the page's
   * reference is empty afterwards; fetch (the browser cache answers) for every export.
   */
  detailGlb: ArrayBuffer;
}

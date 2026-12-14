// Which breeds the slow tests export: the released packages in `breeds/`, or another folder laid out the same
// way, named in K9_SLOW_BREEDS. One place, so every slow file runs on the same dogs.
// Why the other folder: a breed build that is not packaged yet (a fresh Blender export) can be put through
// every pose, part and colour row BEFORE it replaces a live package. Lay it out as
// `<folder>/breeds.json` ({ "<id>": { "live": "<any 12+ characters>" } }) and
// `<folder>/<id>/<first 12 of live>/` holding `detail.glb` and a `manifest.json` (the released breed's own
// will do while its shape keys are the same), then: K9_SLOW_BREEDS=<folder> npm run test:slow.
// Trap: such a run says nothing about what is in `breeds/`. `npm run deploy` never sets the variable.
import { readFileSync } from 'node:fs';

const BREEDS_DIR = process.env.K9_SLOW_BREEDS || 'breeds';

/** Breed id and its index entry, in index order (the app opens the first). */
export const breedsUnderTest = Object.entries(JSON.parse(readFileSync(`${BREEDS_DIR}/breeds.json`, 'utf8')) as Record<string, { live: string }>);

/** The folder of a breed's live revision: `manifest.json` and `detail.glb` are in it. */
export const breedDirOf = (id: string, entry: { live: string }): string => `${BREEDS_DIR}/${id}/${entry.live.slice(0, 12)}`;

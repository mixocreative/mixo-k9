# breeds/ - built breed packages, immutable, and the one live index

`breeds/<id>/<rev12>/` holds a package; `rev12` is the first 12 hex characters of the sha256 of its
`manifest.json` bytes, so a package can never change in place (spec §08). `breeds.json` maps each released breed
to its live and previous revision. Both are written by `npm run package:breed` (`tools/README.md`), never by hand.

`_fixture/` is a tiny synthetic breed so tests run without the asset repo. At Gate 0 it is a manifest only (no
mesh, `files` empty); it is not listed in `breeds.json`, so it can never appear in the app.

Traps:
- Editing a manifest changes its hash: the folder must be renamed to match (a unit test checks `_fixture`).
- Everything here counts against `BREEDS_BUDGET_MB` (the `breeds-budget` guard), `_fixture` included.
- Packages are written by `npm run package:breed`, never copied in by hand: `npm test` re-hashes every file of
  every package against its manifest and every manifest against its folder name, and `npm run guard` checks
  each manifest and `breeds.json` against its schema.
- A `breeds.json` entry without `approvedBy` and `approvedOn` is packaged but not approved (`k9 release` will
  write those). The old `previous` package is not deleted when a third revision arrives; remove it by hand.

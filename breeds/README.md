# breeds/ - built breed packages, immutable, and the one live index

`breeds/<id>/<rev12>/` holds a package; `rev12` is the first 12 hex characters of the sha256 of its
`manifest.json` bytes, so a package can never change in place (spec §08). `breeds.json` maps each released breed
to its live and previous revision. Both are written by `npm run package:breed` (`tools/README.md`), never by hand.

`_fixture/` is a tiny synthetic breed so tests run without the asset repo. At Gate 0 it is a manifest only (no
mesh, `files` empty); it is not listed in `breeds.json`, so it can never appear in the app.

`labrador-placeholder/` ("Labrador (draft base mesh)") is the draft Labrador: a hand-editable low-poly cage in
`blender/placeholder/dogs.blend`, exported as its subdivided surface, packaged so the loader and viewport have a
real skinned, morphed package to read. It is not approved. Editing the cage's shape keeps the triangles (the
topology hash) but a cage with loops added or removed is a new topology and `package:breed` will refuse it under
this id: delete the folder and its `breeds.json` entry first (no saved project depends on a placeholder), then
`npm run package:breed -- blender/placeholder/k9_out/labrador --id labrador-placeholder --title "Labrador (draft base mesh)"`.

Traps:
- Editing a manifest changes its hash: the folder must be renamed to match (a unit test checks `_fixture`).
- Everything here counts against `BREEDS_BUDGET_MB` (the `breeds-budget` guard), `_fixture` included.
- Packages are written by `npm run package:breed`, never copied in by hand: `npm test` re-hashes every file of
  every package against its manifest and every manifest against its folder name, and `npm run guard` checks
  each manifest and `breeds.json` against its schema.
- A `breeds.json` entry without `approvedBy` and `approvedOn` is packaged but not approved (`k9 release` will
  write those). The old `previous` package is not deleted when a third revision arrives; remove it by hand.

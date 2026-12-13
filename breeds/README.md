# breeds/ - built breed packages, immutable, and the one live index

`breeds/<id>/<rev12>/` holds a package; `rev12` is the first 12 hex characters of the sha256 of its
`manifest.json` bytes, so a package can never change in place (spec §08). `breeds.json` maps each released breed
to its live and previous revision; it is empty until the first release.

`_fixture/` is a tiny synthetic breed so tests run without the asset repo. At Gate 0 it is a manifest only (no
mesh, `files` empty); it is not listed in `breeds.json`, so it can never appear in the app.

Traps:
- Editing a manifest changes its hash: the folder must be renamed to match (a unit test checks `_fixture`).
- Everything here counts against `BREEDS_BUDGET_MB` (the `breeds-budget` guard), `_fixture` included.
- Packages are released by `k9 release` (Gate A2 on), never copied in by hand.

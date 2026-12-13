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

## The draft breeds (2026-12-14)

Twenty-one breeds made by `blender/make_breed.py` from the Labrador's cage (1,918 quads, the same vertex
order in every breed) and a generated reference surface (`blender/reference/<id>_hunyuan.glb`). Each is
titled "<Breed> (draft)". What every one of them has: the breed's own body proportions, 50 bones, the 15 fit
sliders, the marking regions, a surface that does not cross itself at rest or at any slider's end, and a
standing export that is Printable (`npm test`). What none of them has been through: a person's eye in
Blender, and the sitting / lying exports of `npm run test:slow`.

**Every breed except the Golden Retriever and the Beagle wears the Labrador's head**, placed and sized to
the reference but not shaped to it: wrapping a drop-eared retriever head onto a flat face or a fox head
folds it. Ears and tails are the Labrador's too; the swappable parts are how a breed gets its own.
The pictures of each (reference, cage, result) are in `blender/reference/compare/<id>/`.

| Breed | Known faults |
| --- | --- |
| `golden-retriever` | head wrapped (plain, near the reference); feathering on legs and tail is a smooth mass |
| `beagle` | head wrapped; tail is a stub (the reference's stands straight up) |
| `german-shepherd` | hind legs wrong: the reference stands stacked (one leg back) and the cage is the same both sides; hind foot too long; tail short |
| `french-bulldog` | needs a flat face and bat ears (parts); body close |
| `pug` | needs a flat face; a lump on the croup where the curled tail was; tail is a stub |
| `dachshund` | body close; head and ears are the Labrador's |
| `chihuahua` | needs an apple head and erect ears (parts); tail is a stub |
| `toy-poodle` | coat clip not modelled; body close |
| `pomeranian` | POOR: the coat swallowed the reference's shape; head too large, body crumpled. Redo by hand |
| `shih-tzu` | needs a flat face; a lump on the croup where the tail loop was; coat not modelled |
| `corgi` | body close; needs erect ears (parts); no tail in the reference |
| `border-collie` | body close; coat feathering not modelled |
| `cocker-spaniel` | body close; long ears are the Labrador's |
| `boxer` | needs a short muzzle; body close |
| `great-dane` | body close; tail short |
| `miniature-schnauzer` | beard and leg furnishings not modelled; a ridge on the croup |
| `shiba-inu` | a lump on the croup where the curled tail was; needs erect ears and a curled tail (parts) |
| `bernese` | body close; coat not modelled |
| `maltese` | coat not modelled; a lump on the croup where the tail loop was |
| `greyhound` | body close; head should be long and narrow; tail short |
| `yorkshire-terrier` | body close; coat and erect ears not modelled |

To redo one after editing it by hand: export from `blender/placeholder/dogs.blend` with the K9 panel, then
`npm run package:breed -- blender/placeholder/k9_out/<id> --id <id> --title "<Breed> (draft)"`.
To rebuild one from its reference (loses hand edits): `make_breed.py "<Breed>" --force`.

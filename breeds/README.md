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
standing export that is Printable (`npm test`). None has been through a person's eye in Blender.

**The packages here are one build behind `blender/placeholder/dogs.blend`.** The second build (same day:
head and limb landmarks, the Multires detail layer, ears and tail left out of the wrap, `defaultParts`) is in
`dogs.blend` and exported to `blender/placeholder/k9_out/<id>/` (not in git), but only the pictures in
`blender/reference/compare/<id>/` show it: `npm run package:breed` refuses 17 of the 22 under their old ids
("topologyRevision changed"), because the K9 export splits each quad on its shorter diagonal and a new shape
splits differently. The owner decides which way to go:
- the placeholder route above (delete `breeds/<id>/` and its `breeds.json` entry, then package; right while
  no saved project depends on a draft), then put `labrador-placeholder` back first in `breeds.json` (the
  tool sorts by id and the app opens the first breed), or
- make the export's triangulation fixed (the same diagonal on every breed), which makes every breed one
  topology for good, then package.
Until then the app shows the first build: every breed except Golden Retriever and Beagle with the Labrador's
head, no default parts.

Checked on the second build's exports, before packaging (2026-12-14): all 22 are 61,376 triangles, 7.9 MB,
read in 15 to 30 ms; the standing export is Printable with no rebuild in 0.5 to 1.2 s; sitting and lying
export Printable (rebuilt, 5 to 7 s) on the Labrador, French Bulldog, Dachshund and Great Dane.

The second build, as judged from its pictures (reference | cage | result; side, three-quarter, head). Ears
and tails are the Labrador's on every breed by design: `defaultParts` names the catalogue ear and tail a new
dog of the breed starts with, and "Breed's own" stays selectable.

| Breed | Reads as its breed? | Head | Default parts | Known faults |
| --- | --- | --- | --- | --- |
| `labrador-placeholder` | yes | own | none | the master; detail layer added, cage unchanged |
| `golden-retriever` | yes | fitted | tail-plume | feathering is a smooth mass; tail thick |
| `beagle` | yes | fitted | ear-pendant | tail root stands proud of the croup |
| `german-shepherd` | body only | fitted, plain | ear-erect, tail-saber | hind legs wrong: the reference stands with one leg back, the cage is the same both sides |
| `french-bulldog` | yes | fitted: flat face, short muzzle | ear-erect, tail-bob | no wrinkles; the own tail is a 9 cm stub |
| `pug` | body yes, head weak | fitted: short muzzle | ear-button, tail-curled | eyes sit high and are bent by the warp; upper croup is the warped master's, not wrapped |
| `dachshund` | yes | fitted | ear-pendant | eyes bent by the warp |
| `chihuahua` | body yes, head NO | fitted, collapsed | ear-erect | muzzle 12 mm long in the reference: nose pad squashed flat, eyes beside it. Redo the face by hand |
| `toy-poodle` | body yes | fitted | ear-pendant, tail-bob | clip not modelled; a bulge under the jaw where the ear coat was; eyes and nose bent |
| `pomeranian` | NO | master's, placed | ear-erect, tail-plume | FAILS: the coat swallowed the reference; a notch behind the mane, long snout. Redo by hand or from a silhouette |
| `shih-tzu` | body only | master's, placed | ear-pendant, tail-plume | needs a flat face: the head is a small Labrador's; coat not modelled |
| `corgi` | yes | fitted: fox muzzle | ear-erect, tail-bob | eyes bent by the warp |
| `border-collie` | body yes | master's, placed | ear-button, tail-plume | the reference's head is turned, so the head is not fitted; feathering not modelled |
| `cocker-spaniel` | yes | fitted | ear-pendant | long ears are the Labrador's; eyes bent |
| `boxer` | yes | fitted: short muzzle, jowls | none | none seen |
| `great-dane` | yes | fitted | tail-saber | none seen |
| `miniature-schnauzer` | body yes | master's, placed | ear-button, tail-bob | beard, brows and leg furnishings not modelled; the own tail hangs level (the reference's is docked, upright) |
| `shiba-inu` | yes | fitted: fox muzzle | ear-erect, tail-curled | eyes bent; upper croup not wrapped |
| `bernese` | yes | fitted | tail-plume | coat not modelled |
| `maltese` | body only | master's, placed | ear-pendant, tail-plume | head is a small Labrador's; coat not modelled |
| `greyhound` | body yes, head weak | fitted | ear-rose, tail-saber | head too short and deep, eyes low; eyes and nose bent by the warp |
| `yorkshire-terrier` | body yes | fitted, plain | ear-erect | coat not modelled |

Where putting each eye or the nose pad back in its own round form made the surface cross itself, it was
left as the warp stretched it (`warp.ownForms` in the tool's JSON line). Eyes left bent: German Shepherd,
Pug, Dachshund, Pomeranian, Shih Tzu, Corgi, Cocker Spaniel, Shiba Inu, Bernese, Maltese, Yorkshire Terrier.
Nose pad left bent: Chihuahua, Miniature Schnauzer. Both: Toy Poodle, Greyhound.

Seen on every breed: with the Labrador's drop ears and the same eyes on each, the heads still read as
relatives of the Labrador. The muzzle length, stop and skull now follow the reference; the breed's ear is the
default part's job, and brows, wrinkles and coat are nobody's yet.

To redo one after editing it by hand: export from `blender/placeholder/dogs.blend` with the K9 panel, then
`npm run package:breed -- blender/placeholder/k9_out/<id> --id <id> --title "<Breed> (draft)"`.
To rebuild one from its reference (loses hand edits): `make_breed.py "<Breed>" --force`.

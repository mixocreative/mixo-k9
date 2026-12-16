# tools/ - commands run with Node on this machine, never shipped to the browser

| File | npm script | Job |
| --- | --- | --- |
| `build-catalogue-index.mjs` | `gen:catalogue` (runs before dev, build and test) | writes `catalogue/index.json` from the catalogue folders |
| `make-wordmark.mjs` | `gen:wordmark` | writes `public/wordmark.svg` |
| `deploy.mjs` | `deploy` | build, test, test:slow, guard, walk, then pushes `dist/` to `gh-pages` (D-CI-1) |
| `k9/package.ts` | `package:breed` | turns a Blender export folder into a breed package and makes it live in `breeds.json` |
| `k9/hashTopology.ts` | | `topologyRevision`: the byte recipe of spec §08, and nothing else |
| `k9/checkCompatibleRevision.ts` | | the rule that lets a new revision replace the live one under the same breed id |

## k9 package

```sh
npm run package:breed -- <folder> --id <id> [--title <text>] [--variant-of <id>] [--licence <text>] [--root breeds]
```

`<folder>` is what the K9 panel's Export writes for one dog. The command reads:

| In the folder | Becomes |
| --- | --- |
| `detail.glb` (required) | shipped as is; its topology, rest bounds, bones and shape keys go in the manifest |
| `landmarks.json`, `{"<id>": [x, y, z]}` in metres in the GLB's frame (Y up) | the manifest's `landmarks`; refused if one lies outside the mesh |
| `breed.json`, any manifest fields only a person can give (`traits`, `coatColours`, `fit`, `shapes`, `defaultParts`, `name` in other languages) | copied into the manifest; anything the tool measures overrides it |
| `region-<id>.<ext>` | shipped, and `<id>` is listed in `regions` |
| every other file (textures) | shipped as is |

It writes `<root>/<id>/<rev12>/` with `detail.glb`, `preview.glb` (the gltfpack LOD), the other files and
`manifest.json`, then sets the id's entry in `<root>/breeds.json`: the new revision is `live`, the old live one
becomes `previous`. Use `--root` with a scratch folder to try a package without touching `breeds/`.

It refuses, and leaves the root as it was, when: the GLB has no mesh, an unindexed primitive or unnamed morph
targets; the manifest does not fit `schemas/manifest.schema.json`; the id is retired; the root would pass
`BREEDS_BUDGET_MB`; or the id already has a live revision and the new one is not compatible with it. An
incompatible change is released under a new id (ASSET-PIPELINE step 9).

Traps:
- The files are `.ts` run by Node itself (type stripping, Node 24). Imports between them carry the `.ts`
  extension, and only erasable syntax works: no `enum`, no parameter properties.
- An id that starts with `_` is a test breed: it is packaged but never listed in `breeds.json`.
- `preview.glb` falls back to a copy of `detail.glb` (with a warning) if gltfpack fails or its output loses a
  joint or a shape key. The command prints which one shipped.
- A package folder is never changed. Packaging the same input twice gives the same revision and writes nothing.

Not built yet: `k9 check` (goldens), `k9 release` (the approval commit, `approvedBy` and `approvedOn`), and
`K9_PACKAGE_ROOT` in the dev server. START-HERE "k9 package: assumptions and debt" has the rest.

## export:dog

```
npm run export:dog -- "<Breed>" [--out <folder>] [--replace] [--blend <file>] [--root <folder>]
```

Exports one dog from `blender/placeholder/dogs.blend` with the K9 panel's own code (Blender headless), to
`blender/placeholder/k9_out/<id>/` or `--out`, and carries the builder's `breed.json` along. `--replace` also
packages it as the app's dog: a draft whose triangles changed is deleted and re-packaged; an approved breed is
refused (saved projects depend on its triangles); `labrador-placeholder` is kept first in `breeds.json`. Try it
with `--root <scratch>` first. Save the .blend before running: Blender reads the file on disk. Blender's path
is `K9_BLENDER` or the 5.2 default.

`pose-demo/` - dev-server page (`npm run dev`, then `/mixo-k9/tools/pose-demo/`): click a test pose and a face on a rigged hand-cage dog to spot bad deformation. Its `dachshund.glb` is made by `blender/export_pose_demo.py` and is not committed (gitignored). Not part of the app build. The dev server sends its files `no-store`, so a re-exported dog shows on a plain reload. **Edit pose**: click a bone dot (at the middle of its bone; picked one turns blue) or pick from the bone list, drag the rings (Undo / Ctrl+Z; Mirror to other side copies the turn onto the .L/.R twin; rings turn on bone axes, world axes or the screen; picking root adds move arrows; Put dog on floor drops the lowest skin point onto the ground; only bones that move skin get dots; the helpers tail_root, breast.* and haunch.* follow their leader bone halfway every frame (main.ts FOLLOW) and get none), then Save writes `pose-demo/saved/<name>.json` through the dev server (`savePoses` in `vite.config.ts`); `blender/import_saved_pose.py` turns that file into a Blender pose.

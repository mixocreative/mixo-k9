# catalogue/ - content as data: one item, one file, its own version

`catalogue/<kind folder>/<id>/<version>.json`, kinds `poses`, `colours`, `markings`, `patterns`, `collars`
(spec §01 "Extension points"). Each file fits `schemas/catalogue-<kind>.schema.json`.

- **Add an item:** one new file. Nothing else changes; `tests/unit/catalogue-extension.test.ts` proves it.
- **Change an item's meaning:** a new version file beside the old one. Released versions are never deleted and
  ids are never reused or renamed. To hide an item, set `"retired": true`.
- **`index.json` is generated and not committed** (`npm run gen:catalogue`, run before dev, build and test).
  Never hand-edit it.
- An item says what it `needs` (bones, capabilities, regions); a breed without them does not list it.
- Code never names an item: the `catalogue-ids` guard fails on an id in `src/`.

At Gate 0 the two items are fixtures (`fixture-pose`, `fixture-colour`); real content replaces them from Gate B.

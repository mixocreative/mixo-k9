# Colour: feature colours, marking layers, soft edges, restore, print relief (design page)

Status: **PROPOSAL, for the owner's approval. Nothing here is built.** Written 2026-12-14. Decision ids below
(D-LAYERS-1 and so on) are proposed names, not yet in DECISIONS.md.

Where this page lives: `research/` holds one earlier note (`breed-popularity.md`, read-only web research) and no
other design pages; the folder is the one the owner named, so a design page goes here until it is approved. On
approval its decisions move to DECISIONS.md and its contracts to the spec (section 12 lists the edits).

Open questions are marked **[Q1]**, **[Q2]** and so on and collected in section 14. Where the page says
"measure", the number is a guess until someone has run it.

---

## 1. Goals and non-goals

Goals
1. A dog owner can set the colour of the iris (each eye separately if they want), the nose and the paw pads,
   and later the tongue. The pupil stays black. Every breed starts with sensible values.
2. Markings become a short list of numbered layers: one colour and one painted shape each. Moving, hiding,
   recolouring and deleting a marking is as easy as painting one.
3. Each breed opens with its own most common markings already painted, so a French Bulldog starts with its black
   mask and a Beagle with its tricolour, and the owner edits from there.
4. A layer can have a soft edge in millimetres, measured over the dog's surface.
5. Every adjustable control can go back to its default, and the app can say honestly when it differs.
6. A single-colour print (resin, FDM) can carry the markings as physical relief: paint guide lines first, a fur
   texture as an experiment.
7. Every saved project keeps opening, and the single paint layer of today becomes Layer 1.

Non-goals
- Blend modes, opacity sliders, layer groups, layer masks, clipping, layer effects. See 2.
- Eye look, blink and tongue sliders in the app (section 15, out of scope).
- Texture maps or UVs. Colour stays per vertex of the detail mesh (D-COLOUR-2). A finer road stays D-COLOURXFER-2.
- Changing how coats and catalogue patterns are chosen. They stay as built (`ColourPanel.tsx`).
- Re-modelling the eye. The separate eyeball mesh is a parallel task; this page only says what it must provide.

## 2. The owner's words, summarised

- Feature colours: iris (same for both eyes by default, switchable for odd-eyed dogs), nose, paw pads, later tongue.
  Pupil is always black. The iris area is part of each breed's defaults.
- Markings are layers. Numbered ("Layer 1, 2, 3"), not named, each with a colour swatch. One layer may cover
  several places (both ears, both eye patches). One colour plus a painted shape; repainting changes the shape,
  changing the colour recolours without repainting. Reorder by drag (top covers the ones below), show or hide,
  delete, at most about 8. The catalogue pattern stays as the bottom layer.
- No blend modes, no opacity, no groups, because the users are not artists.
- Each breed ships default layers (French Bulldog black mask, Beagle tricolour, a Boston-style tuxedo).
- A "Soft edge" slider per layer in mm, 0 crisp, measured over the surface so a feathered edge never bleeds to the
  next leg. Say plainly what the mesh cannot do.
- Restore to default on every adjustable control, visible only when it differs, plus "restore all" per panel; one
  shared component; a guard that every adjustable control uses it.
- For single-colour prints: (a) a shallow groove at every colour boundary for hand painting, (b) hair-direction
  fur texture with a strength setting. Be honest about feasibility. Build (a) first, (b) as an experiment.
- Saved projects keep opening.

Why no blend modes, opacity or groups (the reason to write into DECISIONS): the screen must answer one question,
"which colour is on this spot, and why?". With one colour and a shape per layer, the answer is "the topmost
visible layer that covers it". Opacity makes colours nobody picked (a 60 % red over yellow), which can never be
matched again by choosing a swatch, and a full-colour print needs real colours. Blend modes (multiply, overlay)
give results a non-artist cannot predict or undo. Groups add nesting, so the list is no longer the picture. The
one softness the product needs (a real dog's edge fades) is the per-layer Soft edge, which has a unit a person
understands. Cost of the choice: a layer cannot be "40 % black"; the owner mixes that colour themselves and picks
it. Alternative kept in reserve: none planned.

## 3. What exists today (the starting point)

Read from the code, so the proposal fits it.

- `src/engine/colour/composeCoat.ts`: one pure function, per vertex of the detail mesh, linear light:
  base and lighter belly, then each catalogue pattern layer (`stencil.ts`), then ONE paint layer by its own
  coverage (`layPaint`), then a multiply by `masks.dark`, the darkness read from the mesh's authored vertex
  colours (this is how nose, eyes and pads are "fixed features" today). The viewport (`src/render/syncCoat.ts`)
  and the export (`runExportPipeline.ts` line 130, then `transferColour.ts`) call the same function.
- `src/engine/colour/paintLayer.ts`: the paint is a sparse layer (`PaintLayer`: index, rgba and rest point per
  painted vertex), keyed by `topologyRevision` and vertex count. Same key keeps vertices; another key carries by
  nearest rest point within `PAINT_TRANSFER_REACH_M` (D-REOPEN-2). Saved as `k9-paint-1` in `colour.paint`.
- `src/state/paintStore.ts`: brush state (not saved) and the Undo and Redo steps, which are whole paint layers
  (`PAINT_UNDO_STEPS` 40). Picking a coat or a pattern is not undone (spec 08A says so as debt).
- `src/stages/colour/ColourPanel.tsx` and `PaintPanel.tsx`: the panels. `PaintPanel` has the brush colour well,
  recent colours, size, soft edge (a brush falloff, baked into the stroke), both sides, Undo, Redo, Clear, views,
  and the photo rows ("Project colours" paints colours from the owner's photo).
- Restore pattern to copy: `src/stages/pose/PoseToolsPanel.tsx` shows "Reset this joint"
  (`pose.rotate.resetJoint`, a `Key` with the close icon, rendered only while a joint is selected) and "Back to the
  pose" (`pose.resetAll`). Both live in locale strings `pose.resetJoint` and `pose.resetAll`.
- `src/engine/pose/rigControls.ts` has only `jawOpen` for the face. Not touched here.
- Catalogue: `catalogue/colours/` (15 coats), `catalogue/patterns/` (13 patterns). `catalogue/markings/` does not
  exist yet although the spec (section 01 Extension points) and `schemas/catalogue-markings.schema.json` (a Gate 0
  stub) name a "markings preset"; D-COLOUR-1 replaced that idea. See [Q14].
- Project file: `src/state/projectFile.ts`, `SCHEMA_VERSION = '0.1.0'`, `schemas/project.schema.json` has
  `"schemaVersion": {"const": "0.1.0"}`, `PROJECT_MAX_BYTES` is 4,000,000 and four photos may take 2,400,000 of
  it (`limits.ts` says the paint must fit in the rest).

## 4. Screens

All names follow the spec's rule: `data-ui="<stageId>.<part>"`, unique, never reused. The stage is `colour`; Paint
mode is `colour.paint`. Rows use the existing `Key`, `Slider`, `ColourSwatch` components and the Industrial style;
no colour literals in `src/stages/` (guard `colour-literals`). New components go in `src/ui/` (section 8).

### 4.1 Colour step (`colour`), wide and narrow

Order of the panel, top to bottom (most pressed first, as the phone sheet shows only the first rows):

1. Coat swatches, "As the breed" (as built).
2. **Markings** (new): the layer list. Top of the list is the top of the pile.
   - Row per layer, `data-ui="colour.layer.<n>"` where `<n>` is the layer's number: a drag handle
     (`.drag`), the number ("Layer 3"), the colour swatch (`.swatch`, a colour well; pressing it opens the colour
     well and recolours the whole layer), an eye key for show or hide (`.visible`), and a delete key (`.delete`).
   - A row also has Up and Down keys (`.up`, `.down`) because dragging on a phone sheet that scrolls is unreliable
     and a keyboard user cannot drag. Dragging is the quick way; the keys are the sure way.
   - The selected row (tap) is the layer the brush paints into. It expands to show `Soft edge`
     (`colour.layer.<n>.softness`), its restore key, and a key "Paint this layer" (`colour.layer.<n>.paint`) that
     enters Paint mode with this layer active.
   - Below the list: "Add layer" (`colour.layers.add`), hidden at the cap, replaced by the note "8 layers is the
     most" (`colour.layers.full`).
   - The catalogue pattern is the bottom row, `colour.layers.pattern`: not numbered, not draggable, labelled
     with the pattern's name, with the show or hide key and the pattern's slot colours as today. "No pattern" shows
     no row. It is the only row that is not in the numbered list because the catalogue owns its shape.
   - Layers hidden show a dimmed swatch and "Hidden". A hidden layer is also hidden in the export. Section 9.
3. **Pattern** keys (as built) and its colours.
4. **Features** (new), a section "Eyes, nose and pads":
   - Iris: `colour.feature.iris.both` (a switch "Same colour for both eyes", on by default), then either
     one well `colour.feature.iris` or two, `colour.feature.iris.left` and `colour.feature.iris.right`
     (the dog's left and right, as `headTurn` names its sides). A pupil line of text "Pupil: always black".
   - Nose `colour.feature.nose`, paw pads `colour.feature.pads`, tongue `colour.feature.tongue` (listed only
     when the breed's mesh has a tongue region, so it is absent today).
   - Each control is drawn only when the breed's mesh carries the matching feature region (capability, not a
     breed name). A breed without them shows no row and no gap.
5. Lightness, Lighter belly (as built).
6. **Restore all** (`colour.restoreAll`, "Back to the breed's look"), shown only when anything on the panel
   differs from its default. It restores the coat, pattern and its colours, lightness, belly, features and
   markings to the breed's default set (section 7) as ONE Undo step, with a line "Back to the breed's look. Undo
   if you want yours back." No confirmation dialog, because Undo is one tap away; see [Q9].

The dog stays in view: on a phone the panel is the sheet at the bottom (at most 38 % of the height, scrolling),
so the layer list gets a compact row height of one touch target (44 px) and the list scrolls inside the sheet.

### 4.2 Paint mode (`colour.paint`)

The mode keeps its ways in and out (in by `colour.go.colour.paint`, out by `colour.paint.primary`, Done). What changes:

- **Active layer strip** at the top (`colour.paint.layers`): the numbered swatches in pile order, the active one
  marked, `colour.paint.layer.<n>` each; "New layer" (`colour.paint.layer.add`). It replaces the brush colour well:
  the colour a stroke lays is the active layer's colour. A press on the active layer's swatch
  (`colour.paint.layer.<n>.colour`) opens the colour well and recolours the whole layer (a message under it: "Changes
  the whole layer"). The recent-colours row stays (`colour.paint.recent.<i>`) as a quick way to pick the layer's colour.
- Painting with no layer makes Layer 1 (or the next number) with the last colour used, so a first stroke still
  "just works". [Q3]
- **Brush** key paints coverage into the active layer. **Eraser** removes coverage from the active layer only.
  To take paint off another layer, select that layer. The eraser no longer means "back to the coat underneath";
  it means "off this layer". [Q4]
- **Eyedropper** takes the colour the dog shows at that point and gives it to the active layer (recolour), after
  one line of warning the first time. [Q5]
- Brush size, both sides (`colour.paint.symmetry`), Undo, Redo and the four views are unchanged.
- The brush's own "Soft edge" slider (`colour.paint.softness`) is removed: a stroke lays full coverage and the
  layer's Soft edge does all softening. Two softnesses (one baked into the shape, one on the layer) would make
  the edge impossible to explain, and a baked falloff cannot be tuned afterwards. [Q6]
- **Clear** (`colour.paint.clear`) now clears the active layer's shape (keeps the layer, its colour and its
  place); Delete layer is on the Colour step and the strip. It is one Undo step either way.
- **Project colours** from a photo (`PhotoRows`) creates a new multi-colour layer (section 5.3) so that the photo
  colours do not overwrite the flat colour of the active layer. It uses one of the 8. [Q7]
- Restore here: `colour.paint.restoreAll` appears only when the markings differ from the breed's default set.

### 4.3 Wide and narrow, in short

| | Wide (desktop, tablet landscape) | Narrow (phone) |
| --- | --- | --- |
| Layer list | in the side panel, all rows visible | in the sheet, scrolls, Up and Down keys beside drag |
| Soft edge | slider under the selected row | same, under the selected row |
| Paint mode strip | row of swatches | the same row, horizontal scroll if over 5 |
| Restore keys | right of the control | right of the control, 44 px touch target |

### 4.4 Export step additions (relief)

Under the print profile settings, shown for Resin and FDM only (full colour already prints the colours):
`export.relief.guides` (switch "Paint guide lines") with `export.relief.guides.depth` (0.2 to 0.6 mm, default
0.3 mm), and `export.relief.fur` (switch "Fur texture, experimental") with `export.relief.fur.strength`. Each has
its restore key. Honest notes beside them, section 10.

## 5. Data model

TypeScript-ish; the real files will follow the repo's style (`src/engine/colour/markingLayers.ts`, pure, no
React). Names are proposals.

### 5.1 The layer

```ts
/** One marking: one colour (or, for a photo layer, a colour per vertex) and the shape it covers. */
interface MarkingLayer {
  /** Never reused within a project; the number on screen is `number`, this is for code, undo and tests. */
  id: string;
  /** The number the person sees: "Layer 3". Assigned at creation, kept when others are reordered or deleted. [Q1] */
  number: number;
  visible: boolean;
  /** Sparse coverage per painted vertex of the detail mesh, 0..255, keyed as paintLayer.ts is. */
  shape: SparseCoverage;
  /** Flat layer: one sRGB hex. Photo layer: null, and `shape.rgb` holds a colour per painted vertex. */
  hex: string | null;
  /** Soft edge in millimetres on the dog itself; 0 is as painted. */
  softEdgeMm: number;
  /** For a layer that came from the breed's defaults: its key there; null for one the person made. */
  from: string | null;
}

interface SparseCoverage {
  indices: Uint32Array;        // painted vertices, ascending
  coverage: Uint8Array;        // per painted vertex
  rgb?: Uint8Array;            // 3 bytes per painted vertex, a photo layer only
}

interface MarkingsDocument {
  topologyRevision: string;    // the model the indices belong to (paintLayer.ts rule)
  vertexCount: number;
  points: Float32Array;        // ONE rest-position table for the union of all painted vertices (section 9.2)
  layers: MarkingLayer[];      // bottom to top: layers[0] is the lowest
  nextNumber: number;
}
```

The pile order is the array order, bottom first; the screen shows it reversed (top row first).

Why a flat layer and a photo layer are one type: the owner's wording is "today's single paint layer migrates into
Layer 1 holding its per-vertex colours". Colours per vertex is exactly a photo layer. A person can recolour a photo
layer ("Make it one colour"): its colours are replaced by one hex and its coverage kept; one Undo step.

### 5.2 Features

```ts
interface FeatureColours {
  /** sRGB hex. A key absent means "the breed's default". */
  irisLeft?: string; irisRight?: string;
  irisSame: boolean;        // the switch; on = irisLeft is used for both and irisRight is ignored
  nose?: string; pads?: string; tongue?: string;
}
```

Saved by value (spec rule 5: saved projects store values, not references to a default).

### 5.3 Where it sits in the project

`project.colour` today: `baseHex, base, lightness, lighterBelly, pattern, paint`. New:
`baseHex, base, lightness, lighterBelly, pattern, markings: MarkingsDocument | null, features: FeatureColours`
and `paint` is removed from memory (the file still reads it, section 11). `Coat` in `composeCoat.ts` gets
`markings` and `features` in place of `paint`; `ExportSnapshot.colour` is a `Coat`, so the export gets both with no new
channel (`src/contracts/exportSnapshot.ts`).

### 5.4 What is saved, autosaved, exported, never saved

| Data | Project file | Autosave | Export (ExportSnapshot) | Notes |
| --- | --- | --- | --- | --- |
| Layers: shapes, colours, order, visible, soft edge, number | yes | yes | yes | one code path writes both file and autosave |
| Feature colours | yes | yes | yes | |
| Active layer, selected row, Paint tool, brush size, recent colours | no | no | no | tool state, as `paintStore` today |
| Undo and Redo steps | no | no | no | as today; dropped when another document arrives |
| Feathered coverage (the result of Soft edge) | no | no | no, recomputed from the same function | derived, never stored |
| Relief options (guides, fur, strength, depth) | yes, under `export` | yes | yes | they shape the print |
| Hair direction field | no | no | no | derived from the rig (section 10.3) |

Hidden layers: saved (the person may show them again); in the export they are skipped, so what is seen is what is
printed (D-COLOUR-2: "what is on screen is what the full-colour file holds").

## 6. Composition order (an updated spec section 04B)

Per vertex of the detail mesh, linear light, one function (`composeCoat`), viewport and export both call it:

1. Base colour and lightness.
2. Lighter belly.
3. The catalogue pattern's layers (the bottom marking layer; unchanged).
4. The markings, bottom to top, each visible layer in turn:
   `out = out x (1 - c) + colour x c`, where `c` is the layer's coverage after its soft edge (section 8) and `colour`
   is its hex, or the vertex's own colour for a photo layer. This is the 04B rule, applied once per layer.
5. Features, last, REPLACING the colour (not multiplying) by their region coverage: nose, pads, tongue, iris of each
   eye, then the pupil, always black. Markings never cover them, as a nose stays a nose under white paint today.
6. Anything still dark by the authored vertex colours and not in a feature region (claws, mouth rim, lip) keeps
   today's multiply by `masks.dark`. A mesh with no feature regions (every package built so far) goes on using
   `masks.dark` for all features exactly as now, and the Features section shows nothing for it.

Trap to name in the code comment: the old step "multiply by darkness" and the new step "replace by feature colour"
must not both run on the same vertex, or a light-coloured nose comes out dark. The feature coverage wins and zeroes
the `dark` multiply there.

What to write in the spec: replace the "Layers compose in a fixed order" sentence and bullet list in 04B
"Colour"; update the "Composition rule" bullets (each layer is a colour and a coverage, one per marking layer);
rewrite items 3 and 4 of the Colour list ("Not built: ... eye and nose colours").

## 7. Per-breed defaults: authoring and storage

Two kinds of default per breed, because they differ in size and meaning.

### 7.1 Feature defaults: small data in the manifest

In the breed package `manifest.json`, one new object (additive, so a manifest without it means "no feature
controls"; `lookVersion` is not the place, it names the vocabulary of fit ids):

```json
"featureDefaults": {
  "iris":  { "hex": "#5a3a1e", "irisHalfAngleDeg": 48, "pupilHalfAngleDeg": 18 },
  "nose":  { "hex": "#1a1a1a" },
  "pads":  { "hex": "#2a2020" },
  "tongue": { "hex": "#d06a78" }
}
```

How the iris area is defined: it is a region on the eyeball, not a texture. The eyeball is a separate mesh
(the parallel task) with its pole on the gaze axis. The iris is every vertex within `irisHalfAngleDeg` of the
pole, the pupil every vertex within `pupilHalfAngleDeg`. The numbers are the breed's own (a Pug's iris shows more
than a Greyhound's) and are authored in Blender, which writes them into two vertex attributes of the eyeball mesh,
`_FEATURE_IRIS` and `_FEATURE_PUPIL` (0..1 coverage, the same route as `_REGION_MARK_*` into `MeshData.regions`).
The browser reads coverage and never computes angles; the manifest keeps the numbers so the Blender script can be
re-run and a test can check they agree with the attributes. Nose, pads and tongue are `_FEATURE_NOSE`,
`_FEATURE_PADS`, `_FEATURE_TONGUE` on the body mesh, painted by the owner in Blender as the markings regions are.

What the eyeball mesh must provide (a request to the parallel task, so the two meet): two components (left, right) or
one with `_FEATURE_IRIS_L/_R`; an edge loop at the iris edge and one at the pupil edge, so a per-vertex colour
boundary is a single edge wide; the left eye on +X; enough vertices around the iris ring (32 or more). **Honest
limit:** a dog printed 80 mm tall has an eye about 2 to 3 mm across, the iris about 1.5 mm, the pupil under 1 mm.
Per-vertex colour and the colour transfer to the printed mesh (`transferColour.ts`) may not carry that. Whether the
eye prints as an iris at all must be settled with the Mimaki coupons (O-MIMAKI) [Q10]. On screen it always works.

### 7.2 Default layers: one file in the breed package

`breeds/<id>/<rev12>/markings.json`, format `k9-layers-1` (section 9.2), listed in the manifest `files` with its
hash like any package file. It holds the breed's default layer set and nothing else: each layer with a `key`
(`"mask"`, `"saddle"`, `"tan"`), its hex, soft edge, and shape. Two to five layers per breed, so the owner has room
under the cap of 8.

Why in the breed package and not the catalogue: a painted shape is per-vertex on one breed's own detail mesh. It
means nothing on another breed (the 21 draft breeds share a cage but not a detail surface), and the catalogue's
rule is "one item, works on any breed that has the bones". Why not the manifest: shapes are tens of kilobytes; the
manifest is read on every list. Catalogue patterns stay the right home for cross-breed shapes (tan points, blaze).
A breed default MAY also name a catalogue pattern (`"pattern": "pattern-mask@1"`) as the breed's starting pattern;
this is existing behaviour of `defaultParts`-style data, not new, and `markings.json` carries only the painted
layers. [Q14: whether any breed default should be a catalogue pattern rather than painted layers.]

Authoring, two routes, same file:
1. **In the app (recommended).** A developer-only "Save as breed default" action (behind `?author=1`, never in the
   shipped UI) writes the current layers as `markings.json`, in the exact encoding the app saves. The owner paints
   the French Bulldog mask with the same brush, and what they see is what ships. `npm run package:breed` takes the
   file from `blender/placeholder/k9_out/<id>/markings.json` and adds it to the package. Cost: one small tool.
2. **In Blender.** Vertex-group or colour attributes `_MARK_<key>` on the detail mesh, exported as glTF
   attributes beside `_REGION_MARK_*`; the packager converts them to `markings.json`. Cost: the owner paints
   shapes in a tool that is not the app's, with a different brush, and the packager grows. Kept as the fallback
   for a breed whose shape wants Blender's tools.

Either way the breed's default colours are the typical coat's, and the owner approves them breed by breed
(none is auto-generated). First three: French Bulldog (black mask), Beagle (tricolour: black saddle, tan, white
under it), a Boston-style tuxedo (black body, white chest and blaze). The French Bulldog's default layer is
also what a catalogue "dark mask" pattern already approximates; the layer is the version the owner can recolour and
repaint.

### 7.3 Surviving a topology change (D-REOPEN-2)

- A project COPIES the breed's default layers in when a breed is chosen (spec rule 5: values, not references),
  setting each layer's `from` to its default key. Editing the breed's package later never changes a saved dog.
- Reopen on a compatible revision (same triangles): layers are kept vertex for vertex, as `unpackPaint` does now.
- Another topology key: every layer is carried by nearest rest point within `PAINT_TRANSFER_REACH_M`, using the
  shared `points` table (section 9.2), and the screen says so ("moved", as the paint mode does today). Soft edge is
  recomputed on the new mesh, so it does not drift. A layer whose coverage is lost entirely (no point in reach)
  is kept, empty, with a note, never dropped silently (as paint is never dropped silently now).
- A new revision of a breed ships a new `markings.json` for ITS mesh, authored again against it or carried by the
  same nearest-point transfer by the packager (a tool step, checked by a test that compares painted area before
  and after to within a tolerance). Breed ids that change (a topology change under D-REOPEN-2 means a new id)
  start from the new id's own defaults.
- "Differs from default" is by content hash: each layer stores `from` and a hash of (shape, hex, soft edge, visible)
  at commit; the default carries the same hash. A stroke then its Undo returns to the same hash, so the restore key
  disappears again. After a carry to a new topology the hash will not match, which is true (the shape moved), and
  the key shows.

### 7.4 What a breed switch does to markings [Q8]

Today paint carries across a breed switch by nearest point, which keeps a French Bulldog's mask on a Lab. Proposed:
layers still equal to the OLD breed's defaults (hash unchanged) are replaced by the NEW breed's defaults; layers the
person changed or added are carried by nearest point as now. One Undo step, a notice "Moved your markings to the
new breed, replaced the ones you had not changed."

## 8. Edge softness (Soft edge, per layer)

### 8.1 What the slider means

`softEdgeMm` is the full width of the fade, in millimetres on the real dog's surface (the same unit as the brush
size, which is "on the dog itself"), centred on the painted outline: half the fade inside the outline and half
outside, so the shape does not grow or shrink when the slider moves. 0 gives the shape as painted.

### 8.2 Honest limit

Colour is per vertex and a triangle blends linearly between its vertices, so an edge can never be sharper than one
edge length and a fade cannot be finer than the vertex spacing. The brief says roughly 1 to 2 mm on a true-size
dog; the spec measured the draft Labrador at 3 mm median on the head and paws and 6 mm on the trunk (51,685
vertices), and the surface is now 90,000 triangles (D-SURFACE-1 / D-MODEL-1), so the real figure per breed must be
**measured, not assumed** [Q11]. So under about one local edge length a Soft edge acts as 0. The UI says so: the
slider's first stretch is labelled "Crisp" and the note under it reads "The finest this dog's mesh can show is about
N mm", where N is the median edge length of the loaded mesh around the layer, computed, not a constant. The slider's
range is 0 to 15 mm; values between 0 and N snap to 0.

### 8.3 Algorithm

Compared, for a bounded cost on a phone:

| Option | How | Cost | Verdict |
| --- | --- | --- | --- |
| Euclidean (straight-line) blur | blur by distance in space | cheap | **Rejected**: bleeds across the gap between two legs or an ear and the cheek, the exact failure the brush avoids (D-COLOUR-2 (2)) |
| Smoothing by neighbour rings | k rounds of averaging with edge neighbours | k x edges, simple | Works over the surface, but its width is in rings, not millimetres, and varies with edge length (3 mm head, 6 mm trunk), so "4 mm" would differ by place. **Rejected as the main path** |
| Graph distance (Dijkstra on edge lengths) from the outline | shortest path along the mesh's edges | O(band x log band) | **Chosen** |
| Geodesic (fast marching on triangles) | exact surface distance | more code, similar cost | Not needed: graph distance overestimates by a few percent on a triangulated mesh and the fade is soft anyway. Upgrade later if the error shows |

Chosen, step by step, on REST positions (so it does not depend on pose or fit, as D-COLOUR-2 stores paint):
1. The shape's coverage `c` per vertex; "inside" is `c >= 0.5`.
2. For every mesh edge whose ends are on different sides, place the outline on that edge by linear interpolation of
   the two coverages, and give each end its distance to that point (so the outline is sub-vertex accurate and a
   migrated soft stroke keeps its own contour).
3. A bounded multi-source Dijkstra over the mesh edges (`brush.ts` `buildAdjacency` already builds them) from those
   seeds, stopping at half the fade width on each side. Result: a signed distance `s` (positive inside).
4. Coverage after: `smoothstep(clamp(0.5 + s / softEdgeMm, 0, 1))`. Vertices beyond the band keep `c` rounded to 0 or 1.
5. If `softEdgeMm` is under the local edge length the original `c` is used unchanged (the dead zone above).

Cost: only the band within half the fade of the outline is visited, not the dog. A layer that touches 5 % of 90,000
vertices with a 6 mm fade visits a few thousand. Worst case (an outline everywhere) is the whole mesh, about
90,000 x log, **estimated** at tens of milliseconds on a desktop and a few hundred on a low-end phone; to be measured
at P5 [Q11]. Caches: the result is cached per layer keyed by (shape hash, `softEdgeMm`, topologyRevision) and only
the dragged layer recomputes while a slider moves; the commit happens on release, one Undo step (as a drag is one
command, spec 08A). The viewport recomposes from the cached coverages: eight layers on 90,000 vertices is about two
million multiply-adds, under a frame on a desktop. Memory: Float32 per vertex per layer, 360 KB each, under 3 MB for
eight.

The export runs the same function on the same mesh, then `transferColour.ts` carries the colours to the printed
vertices as now. A rebuilt solid (D-SELF-2) loses detail finer than its voxel, so on a rebuilt export a Soft edge under
the voxel is as good as 0 and the report line says "Rebuilt at 0.32 mm".

Pure module `src/engine/colour/featherCoverage.ts` (input: rest positions, adjacency, coverage, mm; output: coverage),
with its own tests (section 13).

## 9. Undo, migration support and format

### 9.1 Undo

Today only strokes undo (`paintStore.ts`). Proposed: ONE history of marking edits, kept where `paintStore` keeps
it, generalised from "paint layers" to "documents":

- A step is a snapshot of `{ markings, features }`. Layers are immutable objects; a command builds a new document that
  reuses every unchanged layer by reference, so a step costs only what changed (a recoloured layer shares its shape
  arrays with the step before). This is the same trick as "a stroke commits a new layer and never changes the old".
- Each of these is one step: a stroke, Clear, add layer, delete layer, reorder (one drop or one Up or Down press),
  recolour (one commit when the well closes, not per drag tick), show or hide, Soft edge (one per drag, on release),
  a feature colour (same), Restore (one control), Restore all (one step covering all of it), Project colours,
  the breed switch's marking changes.
- Delete is the destructive one, and it is one Undo away. This is why a delete has no confirmation dialog.
- Memory: 40 steps (`PAINT_UNDO_STEPS`) of whole documents is fine because of sharing; the worst case is 40 distinct
  edits of an 8-layer fully painted dog (about 40 x 1 MB). [Q12] whether to cap by bytes as well.
- The "ours" rule stays: a document that arrives from Open, New, a restored autosave or a breed carry is not a step
  of this history and drops the steps, or Undo would bring back another dog's markings.
- Catalogue coat, pattern, lightness and belly stay outside this history (documented debt in the colour README and
  spec 08A). This page does not fix that; it adds nothing that makes it worse. Raise it once as [Q13]: putting the
  coat commands into the same history is a small further step and removes the debt for Colour.

### 9.2 The saved format, `k9-layers-1`

```
colour.markings = {
  format: 'k9-layers-1',
  topologyRevision, vertexCount,
  nextNumber,
  box: [minx, miny, minz, maxx, maxy, maxz],          // as k9-paint-1
  points: base64,                                      // ONE table: gap varint + x,y,z 16-bit, for the union of painted vertices
  layers: [ { id, number, visible, hex | null, softEdgeMm, from, count, data: base64 } ]
}
```

A layer's `data` is, per painted vertex in ascending order, the varint gap and one coverage byte (plus 3 colour bytes for a photo layer).
The rest points are NOT repeated per layer: they are written once in `points` for the union, and a layer stores
indices only. That is the change that makes eight layers fit: `k9-paint-1` costs about 11 bytes per painted vertex
and the project is capped at `PROJECT_MAX_BYTES` 4,000,000 with up to 2,400,000 of it photos, leaving about
1,600,000 characters (base64 inflates by 4/3): a fully painted 90,000-vertex dog in the old format would not fit at all,
and eight layers would be far over. In the new format a layer costs about 2 to 3 bytes per painted vertex, plus a
shared 6 to 8 bytes per vertex of the union. A guard test (section 13) fails the build when a worst-case dog with
8 layers and 4 photos is over the cap. If it cannot be made to fit, raise the cap, the owner's call [Q12].
One bad layer is dropped alone, not the whole document (today's `decodePaint` drops a whole bad layer; here it is per layer,
and the notice names the layer number).

## 10. Relief options for single-colour prints (export)

Both are options for **Resin and FDM** only, off by default, saved in the project's `export` section.

### 10.1 Where they run, and why not through levelSet

The export order in spec section 07: scale is fixed (step 3), the posed body may be rebuilt (step 6, the voxel
`levelSet` of D-SELF-1), colour transferred (8), written and re-imported and checked (9). A body with no
self-intersection is "exported vertex for vertex" today. Relief breaks that: the surface is edited, so it is
always re-checked, and the relief goes AFTER the resolve, on the final body, then through step 9's checks.

Do not build relief through `levelSet`. The voxel is about 1/270 of the longest side on a desktop (0.3 mm on an
80 mm dog) and about 1/170 on a phone (`SDF_MAX_VOXELS_PHONE`, 2,000,000 nodes), so about 0.5 mm. A 0.3 mm
groove, 0.6 mm wide, is below the phone's voxel and about one voxel on a desktop: the field rounds it away. Relief
is made by moving vertices of a refined mesh instead, then checked.

### 10.2 (a) Paint guide lines: build this first

- **Where.** The 0.5 outline of every VISIBLE marking layer's coverage (after Soft edge, so a soft layer gets its
  line at the middle of its fade), plus the catalogue pattern's slot outlines. A layer hidden, or fully covered by a
  layer above, gets none. Two layers of the same colour touching get no line (a person would not paint a border
  there). Where two outlines coincide, one groove.
- **What.** A V groove, depth `guideDepthMm` (default 0.3 mm at print size, 0.2 to 0.6), width 1.5 times the depth
  (about 0.45 mm at default; ABOVE the 0.4 mm FDM nozzle, but a nozzle cannot cut a groove narrower than its own width, and
  a groove only 0.3 mm deep on a 0.2 mm layer is 1 to 2 layers, which prints but is faint). Depth and width are in mm
  AT PRINT SIZE, so the groove is the same on a small and a big print.
- **How.** Refine only near the outline: split triangles crossing it until edges there are about a third of the groove
  width, then move the vertices within half the width inward along their normals by the V profile. Around ten thousand
  to a few hundred thousand extra triangles for a whole dog, not millions. The new surface goes through the solid
  checks like any other file; if the groove creates a self-intersection (a deep groove on a thin ear), the groove is
  skipped there with a warning, never failed.
- **Feasibility.** Resin: fine. FDM: shallow, visible, takes paint, but small details under about 1 mm will blur;
  the Export step says "Guide lines are a hint for paint, not a cut". Full colour: not offered.
- **Cost on a phone.** Memory is the small added mesh plus the layers; time is the outline walk plus the refinement:
  to be measured; expected acceptable, since it grows with outline length, not surface area.

### 10.3 (b) Fur texture: build this as an experiment, desktop only

- **What.** Short ridges that follow the hair: nose to tail along the back and flanks, down the legs, along the tail
  toward its tip, and on the head from the nose back toward the ears. `furStrength` 0 to 1 sets ridge depth up to 0.2 mm
  at print size.
- **The hair direction** is derived, not authored: per rest-pose vertex, take the bone with the highest skin weight,
  use the bone's direction toward its child (legs toward the paw, tail toward the tip, spine toward the tail), project
  it onto the surface tangent, and smooth over a few rings. Pure and testable on a fixture breed; an authored
  override attribute per breed is allowed later.
- **The texture** is displacement of a very dense mesh by an anisotropic noise: long along the flow, a ridge about
  0.5 to 0.8 mm across. It follows the posed surface, so it must be computed after posing.
- **Feasibility, honestly.** Ridges at 0.5 mm need edges of about 0.2 to 0.25 mm. A 80 mm dog has a surface of very
  roughly 15,000 mm2 (estimate), which at that edge length is **around one million triangles**, tens of megabytes
  for the working mesh and an STL or 3MF of 50 to 100 MB, and the self-intersection check
  (`countSelfIntersections.ts`) must run on all of them. A desktop can do it slowly; a phone will run out of memory
  and **must not be offered it** (the switch is disabled on a phone width and says so). An FDM printer with a 0.4 mm nozzle and
  0.12 to 0.2 mm layers cannot print a 0.5 mm ridge of 0.1 mm height: it will show as a faint roughness at best.
  Resin printers can. Slicers also slow on million-triangle files. So (b) is an experiment: build the hair-direction
  field and a desktop-only displacement on one breed, look at the result and at a test print, then decide. Do not
  promise it to owners.
- Fur and groove together: the groove is cut last so the fur never fills it.

## 11. Migration (saved projects keep opening)

- `schemaVersion` `0.1.0` becomes `0.2.0`. `projectFile.ts` writes 0.2.0; the schema's `"const": "0.1.0"` becomes
  an enum of both while the reader migrates. This is a pre-1.0 project schema (D-MIGRATE-1 starts migrators at 1.0.0),
  so it is a plain additive-plus-bump, not a chained migrator; at 1.0.0 the same step becomes migrator 0 to 1.
- Why bump and not stay additive: an older app opening a 0.2.0 file would read it as a dog with no paint, and its next
  Save would destroy the markings. A bump makes the older app refuse the file (`PROJECT-SCHEMA`) instead, which is the
  safe failure.
- Read rules, in order:
  1. `colour.markings` present and `k9-layers-1`: decode.
  2. Else `colour.paint` present and `k9-paint-1` (every file saved today): decode it with `decodePaint`, make ONE photo layer
     (`hex: null`, `rgb` from the paint's colours, coverage from its alpha), number 1, `visible: true`,
     `softEdgeMm: 0`, `from: null`, `nextNumber: 2`, keyed by the paint's own topologyRevision. Its colour result
     is byte-identical to today's, which a test proves (section 13).
  3. Else no markings.
  Never both: if both exist, `markings` wins and `paint` is ignored with a note.
- A file without `colour.features` has none: the breed's defaults. A project opened from before this change on a breed
  whose package has default layers does NOT get them added (it is the owner's dog as saved): markings only come from
  defaults when a breed is chosen, never when a project opens.
- The writer never writes `colour.paint` again. (Keeping it would double the file's size for no reader.)
- `tests/fixtures/project/` gets a 0.1.0 file with paint (the real shape of today's saves) and a 0.2.0 file with
  several layers. `tests/saved/` (the spec's saved-data fixtures) gets both, reopened on every change.
- Autosave uses the same writer and reader (IndexedDB holds the file text), so it migrates the same way; a restored
  old autosave opens as Layer 1. The same `decideProjectLoad` shortcut applies (not built yet).

## 12. Edits the spec and DECISIONS will need (not made here)

DECISIONS.md
- New D-LAYERS-1: markings are numbered layers of one colour and one painted shape; no blend modes, opacity or
  groups, and the reason in section 2; cap 8 (the catalogue pattern does not count). Supersedes the part of D-COLOUR-1
  that says "one paint layer"; D-COLOUR-1 stays for its reasons (D-COLOUR-1 already "replaces the recommended layer
  list": say the new decision restores a layer list, now of painted shapes, and why it is different).
- New D-FEATURE-1: iris, nose, pads, tongue colours; pupil black; iris area is a region on the eyeball, sized per breed;
  features replace colour last and markings never cover them.
- New D-SOFT-1: Soft edge per layer in mm by graph distance on rest positions; the honest limit.
- New D-RESTORE-1: restore shows only when different; one shared component; the guard.
- New D-RELIEF-1: guide lines first, fur an experiment; not through levelSet.
- D-COLOUR-2: (1) the order is now base and belly, pattern, markings bottom to top, features; (3) `colour.paint`
  `k9-paint-1` is read for migration and no longer written, `colour.markings` `k9-layers-1` replaces it; add the
  size note on the project cap.
- D-REOPEN-2: add one sentence that markings follow the same rule per layer.
- New open questions O-xxx for the ones in section 14 the owner leaves open, each with a gate and a default.

TECHNICAL_SPECIFICATION.md
- 04B "Colour": the layer order sentence, items 3 and 4 (features and markings), "Composition rule" bullets, "Paint"
  paragraph (D-COLOUR-2), "Parts" bullet (a swapped ear carries markings by nearest body vertex, as now).
- 04A: the restore key (a shared component) and the new rows.
- 07: relief option step (after resolve, before the checks) and the "vertex for vertex" sentence in "Posed
  self-intersection" (relief is the one case it is edited and re-checked); profile table (relief offered for Resin and FDM).
- 08 "Saved project": the `colour` row (`markings`, `features`), schema version 0.2.0, `export` row (relief).
- 08A: the command list (`setBaseColour`, `setPaint`, `setFeatureColour`, `setRegionColour` become `setMarkings`
  commands: add, delete, reorder, recolour, show or hide, soft edge, restore) and the "As built, Undo exists for paint
  strokes only" sentence.
- 01 Extension points: the "Markings preset" row names `catalogue/markings/` which does not exist; either drop the
  row or define it [Q14]. Add the breed package's `markings.json` and `featureDefaults`.
- 11: the new files.
- `schemas/project.schema.json` (const to enum), `schemas/manifest.schema.json` (`featureDefaults`), a new
  schema for `markings.json`.

Not-spec files: `src/stages/colour/README.md` (table and Traps), `src/engine/export/README.md`, `tests/guards/README.md`
(the new guard), `breeds/README.md` (`markings.json`).

## 13. Tests and guards to add

Pure engine (Node, no WebGL), each beside its module:
- `markingLayers.test.ts`: cap enforced; reorder keeps numbers; delete keeps others' numbers; adding after delete never
  reuses a number; recolour leaves the shape arrays the same objects (structural sharing).
- `composeCoat` (extend `coat.test.ts`): one flat layer equals today's paint at coverage 1; two layers cover in order;
  a hidden layer changes nothing; features replace and are not covered by markings; a mesh with no feature
  regions composes byte-identical to today (golden against the current function's output on the fixture).
- **Migration equality:** a `k9-paint-1` file read as Layer 1 composes to exactly the same colours as the old code did.
- `featherCoverage.test.ts`: width in mm on a plane, a cylinder and two parallel sheets 3 mm apart (the fade does not
  cross the gap: the leg-to-leg case); `softEdgeMm` below the edge length returns the input; outline does not move
  (the 0.5 contour is where it was); monotonic in the slider; sub-edge placement.
- `layersCodec.test.ts`: round trip; one bad layer dropped alone with its number reported; a cut file; an index past
  the mesh; the shared point table.
- Topology carry: same key keeps vertices; another key carries by nearest point; an empty layer is kept (not dropped).
- A **size guard** test: 8 layers, 4 photos at `PHOTO_MAX_CHARS`, a fully painted 90,000-vertex dog stays under
  `PROJECT_MAX_BYTES` (replaces the "Trap" comment in `limits.ts` with a test that fails).
- Hair direction field: unit-length, tangent, continuous across a leg on a fixture rig.
- Groove: a flat plate with one outline gets a groove of the stated depth and width and stays a closed manifold; a thin
  ear is skipped with a warning, not failed.

State:
- History: each command in 9.1 is one step; slider drag is one; Undo of Delete restores the layer with its number;
  an arriving document drops the history.

UI and guards:
- **Restore guard (`tests/guards/restore-control.mjs`, with a `.bad` fixture like the others).** Two parts. (1) Static:
  `src/stages/` may not contain a bare `<input type="range|color|checkbox">`, a `Slider`, or a `ColourWell` that is not
  passed a `restore` prop (a type error already: the prop is required, its value is `{ isDefault, restore }`, or
  `'none'` with a reason string for a control that is not a project value). (2) A DOM test mounts each panel with every
  control set away from its default and fails if a control has no `*.restore` key next to it, then sets them back and
  fails if any remains. An allowlist with reasons exists for tool state that is not part of the dog (brush size,
  both sides, active layer) [Q15]. The static scan alone would pass a control that renders the key wrongly; the DOM test
  alone would miss a panel nobody mounted: both.
- `locale.test.ts`: the new strings exist.
- The stage walk (`tests/walk/`): add a layer, paint, reorder with Down, hide, soft edge, delete, Undo, reload,
  the markings are there; a phone width run.
- `catalogue-ids` and `colour-literals` keep passing (no breed id or colour literal in the new code).

## 14. Open questions for the owner

Numbering of layers
- **[Q1]** Does "Layer 3" keep its number when you drag it or delete Layer 2 (proposed: yes, numbers never change and
  never repeat in a project), or does the number mean place in the pile (renumbers on every drag)? Proposed keeps the
  words stable ("make Layer 3 darker") at the cost of gaps (1, 3, 4).

- **[Q2]** The cap of 8 counts the breed's default layers, a photo layer and hidden layers (proposed: all count, the
  catalogue pattern does not). Is 8 right, or should it be 6 so a phone list stays short?

Behaviour
- **[Q3]** Painting with no layer: auto-create Layer 1 with the last colour (proposed), or ask the person to add one first?
- **[Q4]** Eraser takes paint off the ACTIVE layer only (proposed), or off every layer under the brush?
- **[Q5]** Eyedropper recolours the active layer (proposed); or it picks into "next layer colour" and the layer keeps its own?
- **[Q6]** Remove the brush's own Soft edge in favour of the layer's (proposed)? If you want to keep both, a brush
  softness baked into the shape stays and the layer Soft edge applies on top of it.
- **[Q7]** A photo's "Project colours" makes a new layer using one of the 8 (proposed). Or it replaces one single
  "Photo" layer that does not count toward the cap?
- **[Q8]** On a breed switch: replace untouched default layers with the new breed's, carry the rest (proposed), or carry
  everything as today?
- **[Q9]** "Restore all" with no confirmation because Undo is one tap (proposed), or a confirm on the markings part?

Product limits
- **[Q10]** Does a printed 80 mm dog show an iris? The eye may be under 3 mm; whether Mimaki colour holds it is for the
  O-MIMAKI coupons. Should the Features section tell the person "eye detail is for the screen and large prints"?
- **[Q11]** The Soft edge minimum: the brief says about 2 mm, the draft Labrador measured 3 mm (head) to 6 mm (trunk)
  before the 90,000-triangle surface. Measure the new surface per breed and let the UI show the real figure (proposed).
- **[Q12]** The project cap and the Undo memory: if eight layers plus four photos cannot fit under 4,000,000 bytes even
  with the shared point table, raise the cap, drop to fewer photos, or compress? And cap Undo by bytes too?
- **[Q13]** Put the coat, pattern, lightness and belly commands into the same Undo history while the history is being
  rebuilt (proposed, small), or leave that debt as spec 08A says?

Content
- **[Q14]** The spec still names a catalogue "markings preset" (`catalogue/markings/`, nothing in it). Remove that
  row, or keep it for a shared cross-breed layer set (a "tuxedo" any breed with the right regions could wear)?
  Should any breed default be a catalogue pattern rather than painted layers?
- **[Q15]** Which settings count as "adjustable controls" for the restore guard: only values saved in the project
  (proposed), or also tool state (brush size, both sides)?
- **[Q16]** Breed defaults to author first, in order: French Bulldog (mask), Beagle (tricolour), a Boston-style tuxedo.
  Which breeds and which exact markings, and who approves the colours (the owner, per breed)?
- **[Q17]** Relief: guide lines for Resin and FDM only (proposed) or also Full colour? Default depth 0.3 mm. Is a desktop-only
  fur experiment acceptable, and on which breed first?

## 15. Out of scope for this page

Later: app sliders for blink, eye look and tongue (they will drive `eye.L/R`, `eyelid.upper/lower.L/R` and
`tongue.01..04` through `src/engine/pose/rigControls.ts`, which today has only `jawOpen`).

## 16. Build order: reviewable increments

Each is one commit (or a new pure module and its rewiring as two, as the code principle says), builds on its own
(`commits-check`), and ships with its tests and the docs it changes. Nothing is built before the owner approves.

| # | Commit | Tests | Visible result |
| --- | --- | --- | --- |
| 1 | Shared restore component `src/ui/RestoreKey.tsx` and the restore guard (with its `.bad` fixture); wire it to the controls that exist now (lightness, belly, pattern slot colours, pose sliders, fit sliders) | guard, DOM test, locale | restore keys appear on today's controls only when changed; independent of layers, so it can go first |
| 2 | Pure `markingLayers.ts` (types, cap `MARKING_LAYERS_MAX` in `limits.ts`, add, delete, reorder, recolour) and the new `composeCoat` order | engine tests, migration equality | none yet (the legacy paint is one layer) |
| 3 | `k9-layers-1` codec and the project file: schema 0.2.0, the migration from `k9-paint-1`, fixtures, size guard | codec, fixtures, saved-data | old projects open as Layer 1; the file is the new format |
| 4 | Marking history in the store (generalising `paintStore` undo) and strokes into the active layer | state tests | one layer, Undo as before |
| 5 | Layer list UI on the Colour step and the Paint mode strip, drag and Up and Down, show or hide, delete, cap | DOM, stage walk, phone | the layer list |
| 6 | Pure `featherCoverage.ts` | engine tests | none |
| 7 | Soft edge on the layer (cache, slider, the honest note), brush Soft edge removed | state, walk | Soft edge |
| 8 | Feature regions in the engine (`_FEATURE_*` read into `MeshData.regions`, `featureDefaults` in the manifest schema, composition step 5) | engine tests on a fixture with regions | nothing for old breeds |
| 9 | Features UI (iris, same for both, nose, pads), after the eyeball mesh exists (parallel task) | DOM, walk | feature colours |
| 10 | Breed defaults: `markings.json` in the package, the packager step, copy-in on breed choice, Restore per layer and Restore all, the breed-switch rule | package tests, topology carry | first breed (French Bulldog mask) |
| 11 | The dev-only "Save as breed default" tool | tool test | the owner can author the next breeds |
| 12 | Relief (a), guide lines: outline extraction, groove, export option, report line | geometry tests, a coupon print | guide lines |
| 13 | Relief (b), hair-direction field (pure) | field tests | none |
| 14 | Fur displacement as a desktop-only flag, one breed | size and time recorded | experiment |

Increments 1 to 5 deliver the layer list; 6 to 7 the soft edge; 8 to 9 the features; 10 to 11 the defaults; 12 to 14
the relief. The order can change for the owner: 8 to 9 wait on the eyeball, so 10 can come first.

## 17. Performance budget (summary; all marked figures are estimates to measure)

| Item | Budget | Where it is checked |
| --- | --- | --- |
| Recompose of the whole coat, 90,000 vertices, 8 layers | under one frame (16 ms) on a desktop, under 50 ms on the named phone | a timing test in the calibration harness |
| Soft edge slider drag | one layer's band only; under 100 ms on the named phone during a drag | measured at P5 |
| Memory for layers and caches | under 10 MB | the size guard and a heap check on break |
| Project file with 8 layers, 4 photos | under `PROJECT_MAX_BYTES` | the size guard test |
| Undo | 40 steps, shared layers, typical under 5 MB | the history test |
| Guide-line export | whole-dog extra triangles under 300,000; under the existing export time and memory on a phone | geometry test and P5 |
| Fur texture | desktop only; about 1,000,000 triangles; not offered on a phone | the experiment's own record |

## 18. Risks, short

- The eyeball mesh and its attributes are another task's output: the feature work waits on it and on the "does a 2 mm
  eye print" answer.
- Per-vertex colour is the ceiling for every softness and every small feature (section 8.2), and a rebuilt
  solid's voxel is a second ceiling on a folded pose.
- A layer list is a bigger Colour step on a phone sheet: the 38 % height rule is the constraint to test first.
- Fur is the expensive item and the least certain: it is deliberately last and not promised.

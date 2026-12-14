# src/engine/parts/ - swapped ear and tail parts

Pure code: no React, no Babylon. A catalogue ear or tail part put on a breed, posed with it, and handed to the
viewport (`src/render/syncDog.ts`) and the export (`../export/runExportPipeline.ts`) as triangles. Start at
`joinParts.ts`.

Two ways a part meets the body, chosen per part by what the mesh carries (DECISIONS D-PARTS-2, D-PARTS-3):
- **On a socket (D-PARTS-3, base v2).** The body has no ear or tail of its own; its socket patch is tagged
  (`region_ear_own_*`, `region_tail_own`) and its chain holds no skin. A part with one open root ring of the
  socket's count is seated: the patch is cut off and the part's ring takes the body's posed ring positions
  exactly, so the STL's weld by position closes the seam. No cap, no union for the join.
- **Overlapping (D-PARTS-2, the shipped breeds and every closed part).** The breed's own ear or tail (the skin
  its chain holds) is cut off and capped with a fan; the part is pushed into the hole and the export's rebuild
  unions the two.

| File | Job |
| --- | --- |
| `joinParts.ts` | both, for one dog: `prepareParts` (fit every chosen part, what to cut) and `poseParts` (posed parts, seats and caps as one triangle list) |
| `fitPart.ts` | one part onto one breed: where its root goes, its size, its pose by the breed's bones; finds the socket a part seats on |
| `cutOwnSkin.ts` | the skin a chain holds (`findOwnSkin`), and that skin cut off with the rims of the holes it leaves (`cutOwnSkin`) |
| `socketRing.ts` | a part's open root ring (`findOpenRims`), paired with the socket's rim (`matchRing`), seated on the posed body (`seatRing`) |
| `defaultParts.ts` | which parts a dog wears after a breed switch (`carryParts`) |
| `*.test.ts` | the rules above on boxes; the real breeds are `tests/unit/breed-evaluation.test.ts` and `tests/slow/parts-export.slow.ts` |

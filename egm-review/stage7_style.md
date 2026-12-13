# Stage 7: Critic Review — Style lens

**Target:** `TECHNICAL_SPECIFICATION.md` v0.9 (whole) | **Reviewer:** `egm-style` | **Result:** 0 Blockers, 11 Major, 17 Nits

## Major

* **M1. Binding vs optional wording is unclear** (line 3; §01 stack; §03 "Evaluate FABRIK"; §06 "Consider"; §08 "Suggested layout"). Add after line 3: "Binding: 'must', 'never' and plain imperatives. Not binding: 'proposed', 'candidate', 'consider', 'evaluate' — options a gate or DECISIONS entry settles." Rename "Suggested layout" to "Repository layout" if binding.
* **M2. Untestable requirements** (R20, R22, R23). Rewrite R20 as "Eight archetype launch breeds (O-BREEDS) plus fit controls…"; R22 as "Collars: none, flat, rolled at launch…"; R23 as "every step has a default that exports printable at the qualified size on every profile (T13)". Keep "fool-proof" only as the owner's brief in DECISIONS.
* **M3. "rest" has two meanings** (R01, T01, §04B, §05). Define once: "authored rest" (as sculpted) and "fitted rest" (after `applyFit`); T01 uses fitted rest bone lengths; the loader bounds check uses authored rest. The fit vs "preserve rest curvature" tension may need a requirement change, not only wording.
* **M4. "painting-layout revision" undefined** (§04B, §08 project). Add `paintLayoutRevision` (sha256 of rest-position map + UV layout) to the Revision levels table and use the identifier.
* **M5. "print method" vs "print profile"** (§04A, §04B, §07, state table). Use "print profile" / `printProfile` everywhere; say once the screen label is "Print with". Define "slicer profile" at first use (the named slicer and settings tested in P0s).
* **M6. "step" vs "stage"** (§04A, §04B, §11). State: "Step is the screen word, stage the code word; a step is one or more stages (Export = `export.setup`, `export.running`, `export.result`)."
* **M7. "creator" vs "owner"** (exec summary, §01, §08). If one person, use "owner" throughout including `"approvedBy"`; if two, define both.
* **M8. Broken reference** (§05 mouth parts → §02). Point to ASSET-PIPELINE.md mesh roles.
* **M9. Contracts as run-on prose** (§08 breed package, §08 saved project, §07 validation list). Make the first two Field | Type/unit | Notes tables and the validation checks a bulleted checklist; remove the duplicated "region masks".
* **M10. Jargon unreadable for the owner** (exec summary, requirements). Add a short Terms table after the document map: FK, IK, FDM, GLB, LOD, PBR, SDF, semver, inverse binds, skin weights, Manifold, goldens, Gates and P-prints.
* **M11. Vague words in binding text.** "robust", "where appropriate", "where useful", "obvious", "excessive", "difficult", "gracefully", "gross" (§01, §03, §04, §05, §06, §07, §09). Replace each with a testable rule naming its threshold or owner (e.g. "skipped with a capability notice"; "penetration below the BUILD-PLAN tolerance").

## Nits

1. Exec summary: "output is the first gate" → "the first end-to-end gate delivers…"; "AI-assisted" → "scripted Blender pipeline"; "remain" → "are".
2. §01 verified/unverified sentence is a run-on; split it.
3. §01 retention: hidden actor — "`k9 release` drops the oldest non-live revisions; CI fails if still over budget".
4. §04 `targetNorm` sentence has two parentheticals in a row.
5. §04 "Define ownership/switching rules": say where (`schemas/rig-<ver>.json`).
6. §03 Trap sentence over 50 words; split.
7. §07 repeats where the profile values live; delete one, cite starting-guess sources for resin and Mimaki.
8. §07 Mimaki table cell too long; move the note below the table.
9. Spelling: millimeters/millimetres, color, behavior, license/licence, normalization — pick British.
10. Version history inside binding text ("v0.4 could not confirm", "former 1%", "merged in v0.5"); move to DECISIONS History.
11. `k9 check --all` used before §08 defines it.
12. "goldens" and "re-bless" undefined in §09.
13. "door", "doors in", "work carried/dropped" in §11 are unexplained metaphors.
14. No §10; T11 listed after T14.
15. `setCoatColour` sets the "base colour" layer; rename `setBaseColour`.
16. "FDM" and "Slicer-dependent" on screen break the no-engine-words rule; use "Filament (FDM)", "Printable with tested slicer only", or glossary them.
17. Fit "Size" collides with print size; label it "Shoulder height".

*Not checked: BUILD-PLAN, ASSET-PIPELINE, the house-style skills ("key" = button is assumed a house term).*

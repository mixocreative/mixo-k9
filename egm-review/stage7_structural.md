# Stage 7: Critic Review — Structural lens

**Target:** `TECHNICAL_SPECIFICATION.md` v0.9 and the four-document set | **Standard:** `feature-spec-standard.md` | **Reviewer:** `egm-structural` | **Result:** 0 Blockers, 9 Major, 11 Nits

The split (spec = contracts, BUILD-PLAN = order, DECISIONS = reasons, ASSET-PIPELINE = authoring) is sound. The weaknesses are leaks across those boundaries, duplicated rules, stale pointers, and two sections the standard expects.

## Major

* **M1. Heading hierarchy skips a level** (spec front matter). The front matter goes H1 → H3 while the body uses H2. Make the front-matter headings H2 (or group them under "## 00 / Overview") and move "Status and evidence" right after the summary.
* **M2. No alternatives section; core stack choices have none recorded.** Babylon vs three.js, React, Vite, Manifold vs other Boolean libraries, client-only vs an optional backend, Workers + single-threaded WASM. Add D-STACK entries; end each spec section with "Decisions: …" pointers.
* **M3. No Risks & Mitigations section.** Traps, "(unverified)" tags and O-TOOLS are scattered; security and privacy are never gathered: public assets, the diagnostic bundle, photo handling, IndexedDB, dependency pinning, **untrusted `project.json` input**. Add "## 10 / Risks & mitigations" (risk, kind, where mitigated, status).
* **M4. Authoring and process content in the normative spec.**
  * §03A Blender settings and validator rules belong in ASSET-PIPELINE.
  * Gate scheduling in §03, §04A, §04B, §05 belongs in BUILD-PLAN; use a "Ships at" column in the spec instead.
  * The §07 performance procedure is process, not contract.
  * Version-history notes belong in DECISIONS.
* **M5. Rules stated in several places.**
  * Approval and `assetRevision` placement
  * Retention and rollback
  * `k9 check --all` triggers
  * Coat attachments against the GLB
  * Colour layer order and seams
  * Print-method visibility
  * Geometry evaluation order (5 places)
  * Breed package contents

  State each once in its owning document; point elsewhere.
* **M6. The spec breaks its own single-source rules.**
  * "Prose never lists bones", but the Skeleton contract lists them.
  * Region and preset ids are listed in prose despite `look-<ver>.json`.
  * Numbers copied into prose: 700 MB ×2, 0.10–0.50 mm, 30 FPS and triangle counts, 0.8/0.4 mm, "last 50 lines".

  Mark these as examples or starting guesses, or cut them to pointers.
* **M7. Two sources of truth for editor requirements.** §04 "Editor requirements" predates the guided flow (FK/IK mode, ear/tail sliders) and conflicts with §04A/§04B. Fold it in, or rename it "Pose editing capabilities" with stage ids and screen words.
* **M8. Broken or circular references.**
  * §05 and D-MESH-1 → §02 (mesh roles moved to ASSET-PIPELINE).
  * R16 → §01 has no browser text, and T06 doesn't test it.
  * The §07 tolerance pointer goes spec → BUILD-PLAN → `limits.ts` with no name.
  * "Qualified default sizes" have no DECISIONS entry (add O-SIZE).
  * The WebGL check list is homed in both BUILD-PLAN and START-HERE.
* **M9. Prototype matrix contradicts v0.9.**
  * Golden and Poodle are parked at Gate E, and Komondor is included.
  * Chihuahua, Shiba and Pomeranian have no gate.

  Rewrite the matrix around the eight launch breeds, with entry and coat-upgrade gates; keep Komondor only as a Gate E fixture.

## Nits

1. No §10; T11 listed after T14; T07/T08 lack the "/ Rnn" label; T09 traces to no requirement.
2. P-numbers don't follow gate order (P2 at Gate D); renumber or note they are ids.
3. Gate sections are uneven; use one template: Delivers / Entry / Tests / Pass.
4. D-UI-1 sits in the Open table; rename it O-UI and cite it by id in §04A.
5. Cross-references go one way (DECISIONS → spec only).
6. "Engineering discipline" sits in §08A; move it to §11.
7. "Reference sources" is an H3 inside §11; make it "## References".
8. §11 "Documents and debt" restates D-DOCS-1 and Gate 0; trim to pointers.
9. §07 says twice that the minimums live in `limits.ts`, and promises "the numbers below" though the table has none.
10. Mixed loose and tight lists; the breed package is one ~20-field paragraph with trailing whitespace.
11. No table of contents for a 623-line file; no explicit problem statement; the ASSET-PIPELINE move to the asset repo needs a link plan.

*Not checked: whether external reference links still resolve; technical correctness (other lenses).*

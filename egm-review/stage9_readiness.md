# Stage 9: Implementation Readiness

**Target:** `BUILD-PLAN.md`, `ASSET-PIPELINE.md` with spec and DECISIONS | **Standard:** `implementation-readiness-standard.md` | **Reviewer:** `egm-implementation-readiness`
**Verdict:** Gate 0 **NOT READY**. Gate A **NOT READY**.

Confirmed present locally: `S:\ai\skills\mixo-app-style` (tokens.css, base.css, locale.ts, wordmark script) and `S:\ai\skills\human-code` (commits-check.mjs, folder-maps.mjs).

## Gate 0

* **G0-B1 (Blocker). Schema validation of the spec examples cannot pass.**
  * Nobody is assigned to write the pose, manifest and breeds-index schemas.
  * The examples use truncated hashes (`"41c7…"`), `rigVersion` 0.3.0 where no rig exists yet, and pose keys whose namespaces only arrive at Gate B.

  Fix: list the Gate 0 schemas (stubs allowed); make the examples valid fixtures or exempt the `…` values; move pose-key namespace checks to Gate B.
* **G0-B2 (Blocker). The cube golden needs Gate A deliverables.** It depends on:
  * `evaluateGeometry`
  * a rig with bones
  * an undefined `k9` CLI entry
  * an undefined golden format

  How the fixture GLB is produced is also unstated. Fix: move the golden to Gate A, or specify the stub, the fixture contents and its generator, the golden JSON path and shape, and the CLI entry with its npm script.
* **G0-B3 (Blocker). D-UI-1 is the owner's call.** Tokens, palette, fonts, the k9 palette roles and the contrast guards all depend on it. Fix: the owner decides before Gate 0, and the plan gives values for `--k9-contact` and `--k9-warning-region`.
* **G0-B4 (Blocker). No toolchain is named** (zero-decision rule). Missing: Node and package manager, unit runner, browser runner, schema validator and draft, state library, Babylon pin, lint method. Fix: a Toolchain table with pins and an npm script per guard.
* **G0-M1. Skill pinning is unreachable from CI.** The skills are local paths with no SHA. Fix: commit `vendor/skill-pins.json` with hashes; vendor the two human-code scripts at a pinned SHA; state the `locale.ts` rule (copied base plus a separate k9 strings file, or owned by k9).
* **G0-M2. The registry has no transition table.** Gated stages (`face`, `coat`, `dev.assetPreview`) make "visits every stage" ambiguous. Fix: a from → to table, a `goTo` reason vocabulary, capability gates, and a rule that the walk skips gated-off stages.
* **G0-M3. "Seen failing once" has no evidence form, and the task order is missing.** Fix: a `tests/guards/<guard>.bad/` fixture plus a test that expects failure; an ordered task list (scaffold → deploy → guards → registry → locale → fixture → START-HERE).
* **G0-M4. Deploy target unnamed.** Repo, URL, Vite `base`, workflow file and the WebGL probe are all unnamed. Fix: name each; define the probe as a Playwright + SwiftShader one-frame test.
* **G0-N1.** The size-budget check doesn't say what it measures.
* **G0-N2.** The wordmark command, output path and generated-file header are unstated.

## Gate A

* **GA-B1 (Blocker). The environment table is empty.** The owner fills the Gate A rows: Blender and exporter pin, resin slicer, printer and resin.
* **GA-B2 (Blocker). `rig-0.1.0.json` has no defined bones, frame or meta-schema.** Writing it would mean designing the canonical rig. Fix: either a draft canine bone list with origin and axes, or say Gate A uses fixture-only bones (`root`, `chain_01..03`) and defer anatomy to O-RIG; also give the rig file's own schema.
* **GA-B3 (Blocker). Fixtures have no home or maker.**
  * The asset repo doesn't exist.
  * Nobody is assigned to run Blender (an agent's Blender access is unconfirmed).
  * There is no generator script.

  Fix: create the asset repo or use `tests/fixtures/calibration/`; add `blender/fixtures/make_calibration.py` and the exact export command and settings.
* **GA-M1. Signatures missing for `evaluateGeometry`, the STL writer and the validator.** The GLB parser dependency is also unnamed, and the Gate A subset of §07 checks is unstated.
* **GA-M2. The P0 tolerance has no name or value**, which breaks "thresholds fixed before the run". Write e.g. `VERTEX_PARITY_TOL_M`; add `dump_reference.py` → `<name>.reference.json` with its fields.
* **GA-M3. No Babylon calibration harness.** It is needed for the `__root__`, load-time and device checks. A recipe for the synthetic size-probe GLB is also missing.
* **GA-M4. Gate A results have no destination.** Add `calibration/gate-a-report.md` (fixture, versions, measured values, pass/fail) and update O-TOOLS rows with their sources.
* **GA-M5. The hand-built package's files, minimum manifest fields and hashing command are unstated.**
* **GA-N1.** Whether Gate A depends on Gate 0 or runs in parallel is unsaid.

## Minimum fixes to become ready

**Gate 0:**
1. D-UI-1 decided, with values for the two k9 palette roles.
2. A Toolchain table.
3. The cube golden moved to Gate A, or fully specified.
4. Gate 0 schemas named; examples valid or exempted.
5. Skill SHAs pinned with committed hashes; the `locale.ts` rule stated.
6. A transition table, reason vocabulary and capability gates.
7. Repo, `base`, workflow file and WebGL probe named.

**Gate A:**
1. The environment rows Gate A uses, filled.
2. The rig 0.1.0 bone scope and its meta-schema.
3. The fixture home and maker; generator and reference-dump scripts.
4. Tolerance names and values.
5. Evaluator, STL writer and validator signatures; parser dependency; the check subset.
6. The Babylon harness and the Gate A report artefact.

*Not checked: whether CI, the remote, Pages settings or Blender are reachable by an agent. No tools were run.*

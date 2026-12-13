# Size debt

Files past about 600 lines, each with the reason it is not cut and its next cut (spec §11 "Documents and debt").
Size is what makes you look, never the reason to split: take a cut when a second consumer appears or a routine
change makes you read unrelated text.

Regenerate the list (generated and lock files left out):
`git ls-files | grep -v -e package-lock.json -e '\.svg$' | xargs wc -l | sort -rn | head`

## `TECHNICAL_SPECIFICATION.md` - 670 lines. Not cut.

Why not now: it is the one contract every gate cites by section number (§NN); splitting it now would break those
citations for no reader's gain, and Gate 0 added no second copy of its content.
Next cut: move §10 (Risks) and §11 (Code organisation) into START-HERE.md. START-HERE now holds the stage table,
module map, glossary, state map and recipes that §11 describes, so §11 is the part with a second home; cut it
when either file next changes what §11 says, so the two cannot drift.
Last checked: 2026-12-14.

## No code file is near the line

The largest source files are the stage walk (`tests/walk/stage-walk.spec.ts`) and `START-HERE.md`, both under
300 lines. Check again at the end of each gate.

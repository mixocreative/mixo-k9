#!/bin/bash
# usage: commit_batch.sh "<message>" breed-id...   (explicit paths only; raw GLBs stay uncommitted except the Labrador)
cd /s/ai/k9
msg="$1"; shift
python blender/reference/make_index.py
paths="blender/reference/README.md blender/reference/PROGRESS.md blender/reference/clean_reference.py blender/reference/run_breed.py blender/reference/make_index.py blender/reference/commit_batch.sh blender/reference/verdicts.json blender/reference/raw/INDEX.md blender/reference/raw/INDEX.rows"
for b in "$@"; do paths="$paths blender/reference/${b}_hunyuan.glb $(ls blender/reference/renders/${b}_*.png) $(ls blender/reference/raw/hy*-${b}-seed*.png)"; done
paths="$paths blender/reference/raw/hy2.0-labrador-seed1234-oct512.glb blender/reference/raw/hy2.1-labrador-seed1234.glb blender/reference/rerender.sh"
git add -f $paths && git commit -q -m "$msg

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $paths && git pull -q --rebase --autostash && git push -q && git log --oneline | head -1

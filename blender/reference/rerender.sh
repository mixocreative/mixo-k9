#!/bin/bash
# Re-run the CPU cleanup + renders for every raw GLB in raw/INDEX.rows (deterministic; no GPU). Use after changing clean_reference.py.
cd /s/ai/k9/blender/reference
python - <<'P' | while read tag breed w; do
import re,sys
sys.path.insert(0,'.')
src=open('run_breed.py').read()
W=eval(re.search(r'WITHERS = (\{.*?\})\n',src,re.S).group(1))
for l in open('raw/INDEX.rows'):
    f=l.split('|')[1].strip()[:-4]
    if f.startswith('hy2.1'): continue  # comparison-only meshes never overwrite the shipped GLB
    b=re.match(r'hy[\d.]+-(.+?)-seed',f).group(1)
    print(f,b,W[b])
P
  "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python clean_reference.py -- S:/ai/k9/blender/reference/raw/$tag.glb S:/ai/k9/blender/reference/${breed}_hunyuan.glb $w S:/ai/k9/blender/reference/renders/$breed --raw-prefix S:/ai/k9/blender/reference/raw/$tag --rot 0,0,90 2>&1 | grep -o 'RESULT.*' | cut -c1-120 | sed "s/^/$breed /"
done

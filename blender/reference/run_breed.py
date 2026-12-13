"""One breed, start to finish: codex image -> Hunyuan shape -> raw/ copy + raw renders -> cleaned <breed>_hunyuan.glb.

Run: python run_breed.py <breed-id> [--model 2.0|2.1] [--seed 1234] [--octree 384] [--try N] [--rot 0,0,90] [--flip]
Does not judge anatomy: a person (or the agent) Reads the renders and records the verdict in raw/INDEX.md.
Traps: one GPU job at a time (S:/ai/k9/.tmp/gpu.lock); the loader needs HF/U2NET homes on S: (set by gen_shape*.py).
"""
import json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
HY = "S:/ai/hunyuan3d"
BLENDER = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
LOCK = "S:/ai/k9/.tmp/gpu.lock"
# Withers height in metres (FCI/AKC breed-standard figure, adult male mid-range unless noted); README repeats the table with sources.
WITHERS = {"labrador": 0.57, "golden-retriever": 0.58, "german-shepherd": 0.63, "french-bulldog": 0.30, "pug": 0.30,
           "dachshund": 0.22, "chihuahua": 0.20, "toy-poodle": 0.27, "pomeranian": 0.21, "shih-tzu": 0.26,
           "beagle": 0.38, "corgi": 0.28, "border-collie": 0.53, "cocker-spaniel": 0.39, "boxer": 0.60,
           "great-dane": 0.80, "yorkshire-terrier": 0.22, "miniature-schnauzer": 0.35, "shiba-inu": 0.395,
           "bernese": 0.66, "maltese": 0.23, "greyhound": 0.72}

def arg(name, d=None):
    a = sys.argv; return a[a.index(name) + 1] if name in a else d

breed = sys.argv[1]
model, seed, octree = arg("--model", "2.0"), int(arg("--seed", 1234)), int(arg("--octree", 384))
rot = arg("--rot", "0,0,90"); flip = "--flip" in sys.argv
img = f"{HERE}/images/codex/{breed}.png"
tag = f"hy{model}-{breed}-seed{seed}" + (f"-oct{octree}" if octree != 384 else "")
raw_glb = f"{HERE}/raw/{tag}.glb"
work = f"{HY}/work/{tag}.glb"
os.makedirs(f"{HY}/work", exist_ok=True); os.makedirs(f"{HERE}/raw", exist_ok=True)

os.makedirs(os.path.dirname(LOCK), exist_ok=True)
open(LOCK, "w").write(f"hunyuan3d {model} {breed}")
t0 = time.time()
try:
    cmd = f"{HY}/run_shape{'21' if model == '2.1' else ''}.cmd"
    r = subprocess.run([cmd, img, work, "--seed", str(seed), "--octree", str(octree)], capture_output=True, text=True)
finally:
    os.remove(LOCK)
done = re.search(r"DONE .*", r.stdout)
if not done:
    print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit("generation failed")
shutil.copy(work, raw_glb)  # the untouched Hunyuan output
final = f"{HERE}/{breed}_hunyuan.glb" if "--no-final" not in sys.argv else f"{HY}/work/{tag}_clean.glb"
b = subprocess.run([BLENDER, "-b", "--factory-startup", "--python", f"{HERE}/clean_reference.py", "--", raw_glb, final,
                    str(WITHERS[breed]), f"{HERE}/renders/{breed}", "--raw-prefix", f"{HERE}/raw/{tag}", "--rot", rot] + (["--flip"] if flip else []),
                   capture_output=True, text=True)
res = re.search(r"RESULT (.*)", b.stdout)
if not res: print(b.stdout[-2000:], b.stderr[-1000:]); sys.exit("clean failed")
stats = json.loads(res.group(1))
size = os.path.getsize(raw_glb) / 1e6
tm = re.search(r"time=([\d.]+)s vram_peak=([\d.]+)GiB verts=(\d+) faces=(\d+)", done.group(0))
row = (f"| {tag}.glb | {model} | {breed}.png | {seed} | {octree} | {tm.group(1)} s | {int(tm.group(4)):,} | {size:.0f} MB | pending |")
open(f"{HERE}/raw/INDEX.rows", "a").write(row + "\n")
print(row); print("VRAM peak GiB", tm.group(2)); print(json.dumps(stats))

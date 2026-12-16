"""RETOPO HEAD EARS - runs retopo_head.py for a socket breed with the ear patch moved back or forward along the head until the
R1 ear gates pass (D-EAR-SHIFT). Plain Python (no bpy): it starts Blender itself, once per try.

Why a driver and not a loop inside retopo_head: the patch's place is decided before the head is laid on the target (box_layout), so a
new place is a whole new R1 run (~30 s). The place that suits the breed is only known from the gates: the photo's root line
puts the patch's front edge on a coarse box line, and on a small or domed head (chihuahua, pug, schnauzer, corgi) that edge lies on
the skull's front corner, where the surface wraps round: the ring is bowed, the step-down band leaves it under the skin's tangent
and the ear crosses the head whatever the stand-off (chihuahua 159 crossings at 0..48 mm). One cell further back it is clean.
SHIFTS starts with 0, so a breed that already passes (Beagle, Border Collie, Boxer) gets exactly the run it had.

    python blender/retopo_head_ears.py <breed>_mv.blend "<Name>" --out <breed>_r1.blend [any retopo_head.py argument]
`--selftest` checks the gate. Exit 0 when a shift passes; 1 with the least-crossing try kept as --out otherwise. The chosen shift is "earShift" in the JSON line.
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")
SHIFTS = (0, 1, -1, 2)               # cells back along y from the root line; 0 first (D-EAR-SHIFT)


def passes(r):
    """The R1 socket-ear gates: head 0, ear self 0, ear vs head 0, nothing left at the seat, a quad cage, symmetry exact,
    the skin watertight with the ears welded (D-EAR-EYE: a shift that opened the eye rims passed the crossing gates)."""
    c = r["crossings"]
    return (r["earCrossingsAtSeat"] == 0 and c["head"] == 0 and c["earL"] == 0 and c["earR"] == 0 and c["earVsHead"] == 0
            and r["allQuads"] and r["symmetryMm"] == 0.0 and r.get("skinOpenEdges", 0) == 0)


def run(blend, argv, shift, out):
    cmd = [BLENDER, "-b", "--factory-startup", blend, "--python", os.path.join(HERE, "retopo_head.py"), "--",
           *argv, "--ear-shift", str(shift), "--out", out]
    text = subprocess.run(cmd, capture_output=True, text=True).stdout
    lines = [json.loads(l) for l in text.splitlines() if l.startswith('{"k9": "retopo-head"')]
    return (lines[-1] if lines else None), text


def selftest():
    ok = {"earCrossingsAtSeat": 0, "crossings": {"head": 0, "earL": 0, "earR": 0, "earVsHead": 0}, "allQuads": True, "symmetryMm": 0.0}
    assert passes(ok)
    assert not passes({**ok, "crossings": {**ok["crossings"], "earVsHead": 1}})
    assert not passes({**ok, "crossings": {**ok["crossings"], "head": 1}})
    assert not passes({**ok, "earCrossingsAtSeat": 3})
    assert not passes({**ok, "skinOpenEdges": 24})
    print("retopo_head_ears selftest ok")


def main():
    if sys.argv[1:] == ["--selftest"]:
        return selftest()
    blend, rest = sys.argv[1], sys.argv[2:]
    out = rest[rest.index("--out") + 1]
    argv = [a for i, a in enumerate(rest) if a != "--out" and rest[i - 1] != "--out"]
    best = None
    for shift in SHIFTS:
        tmp = f"{out}.s{shift}.blend"
        report, text = run(blend, argv, shift, tmp)
        if report is None:
            print(f"shift {shift}: no report\n{text[-600:]}")
            continue
        bad = sum(report["crossings"][k] for k in ("head", "earL", "earR", "earVsHead"))
        print(f"shift {shift}: head {report['crossings']['head']} earL {report['crossings']['earL']} earR {report['crossings']['earR']} "
              f"earVsHead {report['crossings']['earVsHead']} tried {len(report['hugTried'])}")
        if passes(report) or best is None or bad < best[0]:
            if best is not None and os.path.exists(best[2]) and best[2] != tmp:
                os.remove(best[2])
            best = (bad, report, tmp)
        else:
            os.remove(tmp)
        if passes(report):
            break
    if best is None:
        sys.exit(1)
    shutil.move(best[2], out)
    print(json.dumps(best[1]))
    sys.exit(0 if passes(best[1]) else 1)


if __name__ == "__main__":
    main()

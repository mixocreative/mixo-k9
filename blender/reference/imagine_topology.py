"""Imagine a quad topology on each breed photo, inside the owner's own drawn part outlines, for the owner to judge first.

Owner, 2026-12-16: "you should imagine that on image first" - design the edge loops on the photo before anything is built.
Input: images/<id>/drawing.json (draw.html: one closed outline per stroke, tagged with its part). Output:
images/<id>/imagined/<view>.png (photo + loops) and <view>_wire.png (loops alone), shown by draw.html's "Imagined" layer.
  python blender/reference/imagine_topology.py <id> [<view> ...]
Each stroke gets loops by its part (LAYOUT):
  ring  - eye, nose: RING_LOOPS loops round it, RING_SPOKES spokes; the loops an eye or nostril needs round it;
  ribbon- mouth: a strip along the lip line, a loop above and below;
  tube  - everything else: the outline split at its two ends (furthest apart along its long axis) into two sides, each side
          resampled to the same number of points by arc length and joined rung by rung (a Coons-style grid): the rungs are
          the part's rings seen side on, and they bend with the part (neck, tail) where straight slices would not.
Front view: one half only (the dog's left), the middle parts made mirror-symmetric about the nose's line (symmetric), a
white centre line. Paws: their own rows, toes and pads (paw). Head density per breed: HEAD_DENSITY. Parts in VIEW_AXIS take
their rings straight across that axis; a nearer part hides the lines drawn under it (far to near:
by part, legs by how low their paw sits), except eye, nose and mouth. Trap: rung count comes from the part's length over its width so the quads stay near square; `across` is how many quads one
ring has across the visible side (the far side is the mirror, not drawn).
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

IMAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
RING_LOOPS = (1.0, 0.7, 0.4)
NOSE_LOOPS = (1.35, 1.0, 0.7, 0.4)      # the nose gets an extra loop outside it: the muzzle must curve into it (owner, 2026-12-17)
RING_SPOKES = 8
RIBBON_PX = 8
LAYOUT = {"eye": "ring", "nose": "ring", "mouth": "ribbon", "ear": 3, "head": 10, "neck": 4, "body": 6, "leg": 4, "tail": 2}
HEAD_DENSITY = {}                       # breed id -> head `across` for breeds whose head needs more (wrinkles, flews): owner's call
# image axis a part's rings run along, per view (top to bottom unless named); others: the outline's long axis (tube).
# Side body sliced upright: its tube grid bent where the owner's outline runs into the neck ("body didn't fit well").
VIEW_AXIS = {"side": {"leg": (0.0, 1.0), "ear": (0.0, 1.0), "body": (1.0, 0.0)},
             "front": {"leg": (0.0, 1.0), "ear": (0.0, 1.0), "body": (0.0, 1.0), "neck": (0.0, 1.0), "head": (0.0, 1.0)}}
CENTRAL = ("head", "neck", "body", "nose", "mouth")   # on the midline in a front view: made mirror-symmetric
# The side view's skeleton: every bone of the rig (RIG_BONES, as rig_handwork builds it; "root" is the ground origin, the
# .R side mirrors .L). Each chain is (bone names, landmark path): one mark per joint, or a two-mark path split evenly into
# the chain's bones. "outline:<part>" chains follow that part's drawn outline from the end nearest the first mark, so a curly
# tail curls. Every joint gets JOINT_RINGS rings in the part it sits in (owner: "more loops so animation does not look weird").
# Guard: check_rig_coverage() fails when a rig bone has no chain, so the picture cannot silently leave a bone out again.
RIG_BONES = ("root pelvis spine.01 spine.02 spine.03 spine.04 neck.01 neck.02 head snout jaw tongue.01 tongue.02 tongue.03 "
             "tongue.04 eye.L eye.R eyelid.upper.L eyelid.upper.R eyelid.lower.L eyelid.lower.R ear.01.L ear.02.L ear.03.L "
             "ear.01.R ear.02.R ear.03.R scapula.L upper_arm.L forearm.L front_pastern.L front_paw.L scapula.R upper_arm.R "
             "forearm.R front_pastern.R front_paw.R tail.01 tail.02 tail.03 tail.04 tail.05 thigh.L shin.L hind_pastern.L "
             "hind_paw.L thigh.R shin.R hind_pastern.R hind_paw.R").split()
CHAINS = [
    (["pelvis"], ["pelvis", "tail_root"]),
    (["spine.01", "spine.02", "spine.03", "spine.04"], ["pelvis", "spine_mid", "neck_base"]),
    (["neck.01", "neck.02"], ["neck_base", "head_joint"]),
    (["head", "snout"], ["head_joint", "stop", "nose"]),
    (["jaw"], ["jaw_hinge", "jaw_tip"]),
    (["tongue.01", "tongue.02", "tongue.03", "tongue.04"], ["tongue_root", "tongue_tip"]),
    (["ear.01.L", "ear.02.L", "ear.03.L"], ["ear_root_front.L", "outline:ear"]),
    (["tail.01", "tail.02", "tail.03", "tail.04", "tail.05"], ["tail_root", "outline:tail"]),
    (["scapula.L", "upper_arm.L", "forearm.L", "front_pastern.L", "front_paw.L"],
     ["neck_base", "shoulder.L", "elbow.L", "wrist.L", "paw.front.L", "toe.front.L"]),
    (["thigh.L", "shin.L", "hind_pastern.L", "hind_paw.L"], ["hip.L", "knee.L", "hock.L", "paw.hind.L", "toe.hind.L"]),
]
EYE_BONES = ["eye.L", "eyelid.upper.L", "eyelid.lower.L"]       # pivot on the eye mark: drawn as a ring with its lid arcs
INSIDE_MOUTH = ("tongue.01",)                                     # chains drawn pink: inside the closed mouth
JOINT_RINGS = (-0.35, 0.0, 0.35)


def check_rig_coverage():
    drawn = {n for names, _ in CHAINS for n in names} | set(EYE_BONES) | {"root"}
    missing = [b for b in RIG_BONES if b not in drawn and b.replace(".R", ".L") not in drawn]
    assert not missing, f"rig bones with no chain in the picture: {missing}"


def chain_points(names, path, marks, outlines):
    """Joint points of one chain (len(names) + 1 of them), or None when its marks are missing."""
    if path[-1].startswith("outline:"):
        part = path[-1].split(":")[1]
        if part not in outlines or path[0] not in marks:
            return None
        return outline_chain(outlines[part], np.asarray(marks[path[0]], float), len(names))
    if not all(n in marks for n in path):
        return None
    pts = np.asarray([marks[n] for n in path], float)
    return pts if len(pts) == len(names) + 1 else at_share(pts, np.linspace(0, 1, len(names) + 1))


PAW_SHARE = 0.2                         # the bottom share of a leg's height that is paw
PAW_ROWS = 4
PAD = (210, 70, 110)
TOE = (255, 200, 120)
SEE_THROUGH = ("eye", "nose", "mouth")         # drawn on the head, hide nothing under them
COLOURS = {"eye": (40, 200, 255), "nose": (255, 60, 200), "mouth": (255, 40, 40), "ear": (255, 200, 0),
           "head": (120, 255, 120), "neck": (0, 220, 180), "body": (90, 150, 255), "leg": (255, 150, 30), "tail": (210, 120, 255)}


def resample(points, n, closed=False):
    """n points evenly spaced by arc length along the polyline (closed: back to the start)."""
    p = np.asarray(points, float)
    if closed:
        p = np.vstack([p, p[:1]])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    t = np.linspace(0, d[-1], n)
    return np.column_stack([np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])])


def at_share(line, ts):
    """Points at arc-length shares `ts` (0..1) along a polyline."""
    line = np.asarray(line, float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    return np.column_stack([np.interp(np.asarray(ts) * d[-1], d, line[:, k]) for k in (0, 1)])


def sides(outline):
    """The closed outline split at its two ends (the long axis's extremes) into two sides running end to end."""
    p = resample(outline, 240, closed=True)[:-1]
    c = p.mean(axis=0)
    axis = np.linalg.svd(p - c)[2][0]
    s = (p - c) @ axis
    i0, i1 = int(np.argmin(s)), int(np.argmax(s))
    m = len(p)
    return p[[(i0 + k) % m for k in range((i1 - i0) % m + 1)]], p[[(i0 - k) % m for k in range((i0 - i1) % m + 1)]]


def outline_chain(outline, root, bones):
    """bones + 1 joint points along a part outline's centre line, from the end nearest `root`: the chain bends with the
    drawn tail or ear, so a curly tail curls (owner: "it cannot be one bone, some breeds have curly tails")."""
    side_a, side_b = sides(outline)
    mids = 0.5 * (at_share(side_a, np.linspace(0, 1, 201)) + at_share(side_b, np.linspace(0, 1, 201)))
    if np.linalg.norm(mids[-1] - root) < np.linalg.norm(mids[0] - root):
        mids = mids[::-1]
    return at_share(mids, np.linspace(0, 1, bones + 1))


def tube(outline, across, joints=()):
    """(rungs, rails) point lists of a quad grid filling a closed outline along its long axis; each joint inside it gets
    JOINT_RINGS rungs, placed at the share of the rung that passes nearest the joint (neck, tail, head)."""
    side_a, side_b = sides(outline)
    length = 0.5 * (np.linalg.norm(np.diff(side_a, axis=0), axis=1).sum() + np.linalg.norm(np.diff(side_b, axis=0), axis=1).sum())
    width = np.median(np.linalg.norm(resample(side_a, 30) - resample(side_b, 30), axis=1))
    n = max(3, int(round(length / max(width / across, 1.0))))
    ts = list(np.linspace(0, 1, n + 1))
    if joints:
        fine = np.linspace(0, 1, 201)
        mids = 0.5 * (at_share(side_a, fine) + at_share(side_b, fine))
        extra = []
        for j in joints:
            t = fine[int(np.argmin(np.linalg.norm(mids - np.asarray(j, float), axis=1)))]
            extra += [t + k * width / length for k in JOINT_RINGS]
        extra = [t for t in extra if 0 < t < 1]
        ts = sorted([t for t in ts if t in (0, 1) or all(abs(t - e) > 0.5 / n for e in extra)] + extra)
    a, b = at_share(side_a, ts), at_share(side_b, ts)
    n = len(ts) - 1
    rungs = [[a[k] + (b[k] - a[k]) * j / across for j in range(across + 1)] for k in range(n + 1)]
    rails = [[r[j] for r in rungs] for j in range(across + 1)]
    return rungs, rails


def sliced(outline, across, axis, joints=()):
    """(rungs, rails) of a grid cut straight across `axis` (an image direction) at even levels between the outline's ends:
    each rung runs between the outline's outermost crossings at that level. For legs and ears: matching the two sides point
    by point drew diagonal rungs where an irregular leg outline's sides differ in length (Dachshund front view)."""
    p = resample(outline, 240, closed=True)[:-1]
    axis = np.asarray(axis, float)
    side = np.array([-axis[1], axis[0]])
    s = p @ axis

    def cut_at(level):
        q = p - axis * level
        cut = []
        for a, b in zip(q, np.roll(q, -1, axis=0)):
            da, db = a @ axis, b @ axis
            if da * db < 0:
                cut.append(a + (b - a) * (da / (da - db)) + axis * level)
        if len(cut) < 2:
            return None
        return min(cut, key=lambda x: x @ side), max(cut, key=lambda x: x @ side)
    probe = [c for c in (cut_at(v) for v in np.linspace(s.min(), s.max(), 22)[1:-1]) if c]
    width = np.median([np.linalg.norm(hi - lo) for lo, hi in probe])   # typical, not widest: a wide shoulder made 3 rungs
    n = max(3, int(round(np.ptp(s) / max(width / across, 1.0))))
    levels = list(np.linspace(s.min(), s.max(), n + 1)[1:-1])
    extra = sorted(np.asarray(j, float) @ axis + k * width for j in joints for k in JOINT_RINGS)
    extra = [v for v in extra if s.min() < v < s.max()]
    step = np.ptp(s) / n
    levels = sorted([v for v in levels if all(abs(v - e) > 0.5 * step for e in extra)] + extra)   # a joint's rings replace the even ones near it
    rungs = []
    for level in levels:
        c = cut_at(level)
        if c:
            lo, hi = c
            rungs.append([lo + (hi - lo) * j / across for j in range(across + 1)])
    rails = [[r[j] for r in rungs] for j in range(across + 1)]
    return rungs, rails


def ring(outline, loops_at=RING_LOOPS):
    p = resample(outline, 48, closed=True)[:-1]
    c = p.mean(axis=0)
    loops = [list(c + (p - c) * k) + [c + (p[0] - c) * k] for k in loops_at]
    spokes = [[c + (p[i] - c) * loops_at[0], c + (p[i] - c) * loops_at[-1]] for i in range(0, len(p), len(p) // RING_SPOKES)]
    return loops, spokes


def symmetric(outline, mid):
    """The outline made mirror-symmetric about the vertical line x = mid: at each height the half-width is the mean of its
    left and right reach (owner: "sides have to be symmetrical")."""
    p = resample(outline, 240, closed=True)[:-1]
    ys = np.linspace(p[:, 1].min(), p[:, 1].max(), 60)[1:-1]
    half = []
    for y in ys:
        xs = [a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in zip(p, np.roll(p, -1, axis=0))
              if (a[1] - y) * (b[1] - y) < 0]
        if len(xs) >= 2:
            half.append((y, 0.5 * (max(max(xs) - mid, 0) + max(mid - min(xs), 0))))
    right = [(mid + w, y) for y, w in half]
    return [(mid, p[:, 1].min())] + right + [(mid, p[:, 1].max())] + [(mid - w, y) for y, w in half[::-1]]


def paw(outline, view, faces_left):
    """Paw detail inside the bottom PAW_SHARE of a leg outline: (grid lines, toe loops, pad loops) as point lists.
    Front view: PAW_ROWS rows and four toes side by side, each with a loop at its tip. Side view: two toes seen (the others
    behind them) toward the nose, a toe pad under each and the big pad behind them (owner: "paw needs to show toes, and
    paw pads")."""
    p = np.asarray(resample(outline, 240, closed=True)[:-1])
    bottom, top = p[:, 1].max(), p[:, 1].min()
    ph = PAW_SHARE * (bottom - top)
    lines, toes, pads = [], [], []

    def span(y):
        xs = [a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) for a, b in zip(p, np.roll(p, -1, axis=0)) if (a[1] - y) * (b[1] - y) < 0]
        return (min(xs), max(xs)) if len(xs) >= 2 else None
    ellipse = lambda cx, cy, rx, ry: [(cx + rx * np.cos(t), cy + ry * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 25)]
    for k in range(PAW_ROWS + 1):
        y = bottom - ph + ph * k / PAW_ROWS * 0.95
        sp = span(y)
        if sp:
            lines.append([(sp[0], y), (sp[1], y)])
    if view == "front":
        sp = span(bottom - 0.45 * ph)
        if not sp:
            return lines, toes, pads
        lo, hi = sp
        w = hi - lo
        for k in range(4):
            toes.append(ellipse(lo + (k + 0.5) * w / 4, bottom - 0.3 * ph, 0.11 * w, 0.28 * ph))
            if k:
                x = lo + k * w / 4
                lines.append([(x, bottom - ph), (x, bottom - 0.05 * ph)])
    else:
        # the foot's length is read near the ground: higher up the span is the narrow ankle, which put the toes mid-leg
        sp = span(bottom - 0.12 * ph)
        if not sp:
            return lines, toes, pads
        lo, hi = sp
        w = hi - lo
        at = (lambda t: lo + t * w) if faces_left else (lambda t: hi - t * w)
        for k in range(3):                             # three toes seen from the side, front of the foot
            cx = at(0.12 + 0.2 * k)
            toes.append(ellipse(cx, bottom - 0.28 * ph, 0.1 * w, 0.27 * ph))
            pads.append(ellipse(cx, bottom - 0.03 * ph, 0.07 * w, 0.05 * ph))
            x = at(0.22 + 0.2 * k)
            lines.append([(x, bottom - 0.7 * ph), (x, bottom - 0.02 * ph)])
        pads.append(ellipse(at(0.82), bottom - 0.06 * ph, 0.13 * w, 0.09 * ph))   # the big pad behind the toes
    return lines, toes, pads


def ribbon(line):
    p = resample(line, max(6, len(line) // 6))
    d = np.gradient(p, axis=0)
    nrm = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    rows = [p + nrm * RIBBON_PX * k for k in (-1, 0, 1)]
    return [list(r) for r in rows], [[r[i] for r in rows] for i in range(len(p))]


def imagine(breed_id, view, strokes, marks):
    photo = Image.open(os.path.join(IMAGES, breed_id, f"{view}.png")).convert("RGBA")
    axis_of = VIEW_AXIS.get(view, {})
    across_of = dict(LAYOUT, head=HEAD_DENSITY.get(breed_id, LAYOUT["head"]))
    body = next((st["points"] for st in strokes if st["part"] == "body"), None)
    faces_left = body is None or "nose" not in marks or marks["nose"][0] < np.mean([q[0] for q in body])
    mid = None
    if view == "front" and "nose" in marks:          # one half only, mirror-symmetric: the dog's left (the picture's right)
        mid = float(marks["nose"][0])
        strokes = [dict(st, points=symmetric(st["points"], mid)) if st["part"] in CENTRAL else st for st in strokes
                   if st["part"] in CENTRAL or np.mean([q[0] for q in st["points"]]) >= mid]
    wire = Image.new("RGBA", photo.size, (0, 0, 0, 0))
    order = ["body", "neck", "head", "tail", "leg", "ear", "mouth", "nose", "eye"]
    # far to near: by part, and legs by how low their paw sits (lower in the picture = nearer the camera)
    depth = lambda st: (order.index(st["part"]) if st["part"] in order else 0, max(p[1] for p in st["points"]))
    counts = {}
    chains = []
    if view == "side":
        check_rig_coverage()
        outlines = {st["part"]: st["points"] for st in strokes if st["part"] in ("tail", "ear")}
        marks = dict(marks)
        for names, path in sorted(CHAINS, key=lambda c: not c[1][-1].startswith("outline:")):   # outline chains first:
            pts = chain_points(names, path, marks, outlines)                                    # the spine then meets the
            if pts is not None:                                                                 # tail where it starts
                chains.append((names, pts))
                marks[path[0]] = list(pts[0])
    rig_joints = [q for names, pts in chains if names[0] not in INSIDE_MOUTH for q in pts]
    for st in sorted(strokes, key=depth):
        part, pts = st["part"], st["points"]
        if len(pts) < 4:
            continue
        if part not in SEE_THROUGH:                 # a nearer part hides the lines already drawn under it
            cover = Image.new("L", photo.size, 0)
            ImageDraw.Draw(cover).polygon([tuple(q) for q in pts], fill=255)
            alpha = np.array(wire)[:, :, 3]
            alpha[np.array(cover) > 0] = 0
            wire.putalpha(Image.fromarray(alpha))
        d = ImageDraw.Draw(wire)
        kind = across_of.get(part, 3)
        if kind == "ring":
            a, b = ring(pts, NOSE_LOOPS if part == "nose" else RING_LOOPS)
        elif kind == "ribbon":
            a, b = ribbon(pts)
        elif part in axis_of:
            inside = Image.new("L", photo.size, 0)
            ImageDraw.Draw(inside).polygon([tuple(q) for q in pts], fill=255)
            joints = [q for q in rig_joints if inside.getpixel((int(q[0]), int(q[1])))]
            a, b = sliced(pts, kind, axis_of[part], joints)
            a = a + [list(resample(pts, 120, closed=True))]           # the outline itself closes the grid
        else:
            inside = Image.new("L", photo.size, 0)
            ImageDraw.Draw(inside).polygon([tuple(q) for q in pts], fill=255)
            joints = [q for q in rig_joints if inside.getpixel((int(q[0]), int(q[1])))]
            a, b = tube(pts, kind, joints)
        col = COLOURS.get(part, (255, 255, 255))
        for seg in list(a) + list(b):
            d.line([tuple(q) for q in seg], fill=col + (235,), width=2)
        if part == "leg":                             # the paw: its own denser rows, toes and pads over the leg grid
            bottom, top = max(q[1] for q in pts), min(q[1] for q in pts)
            zone = Image.new("L", photo.size, 0)
            ImageDraw.Draw(zone).polygon([tuple(q) for q in pts], fill=255)
            zone = np.array(zone) > 0
            zone[: int(bottom - PAW_SHARE * (bottom - top)), :] = False
            alpha = np.array(wire)[:, :, 3]
            alpha[zone] = 0
            wire.putalpha(Image.fromarray(alpha))
            d = ImageDraw.Draw(wire)
            d.line([tuple(q) for q in resample(pts, 160, closed=True)], fill=col + (235,), width=2)
            lines, toes, pads = paw(pts, view, faces_left)
            for seg in lines:
                d.line([tuple(q) for q in seg], fill=col + (235,), width=2)
            for seg in toes:
                d.line([tuple(q) for q in seg], fill=TOE + (255,), width=2)
            for seg in pads:
                d.line([tuple(q) for q in seg], fill=PAD + (255,), width=2)
        counts[part] = counts.get(part, 0) + max(len(a) - 1, 0) * max(len(b) - 1, 0)
    if view == "side":                                # the bones over everything, joints as rings
        d = ImageDraw.Draw(wire)
        for names, pts in chains:
            col = (255, 120, 170, 255) if names[0] in INSIDE_MOUTH else (255, 255, 255, 255)
            d.line([tuple(q) for q in pts], fill=col, width=3 if names[0] in INSIDE_MOUTH else 4)
            for x, y in pts:
                d.ellipse([x - 6, y - 6, x + 6, y + 6], outline=col, width=3)
        if "eye.L" in marks:                          # eye and lid pivots
            x, y = marks["eye.L"]
            d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(255, 255, 255, 255), width=3)
            d.arc([x - 16, y - 16, x + 16, y + 16], 200, 340, fill=(255, 255, 255, 255), width=3)
            d.arc([x - 16, y - 16, x + 16, y + 16], 20, 160, fill=(255, 255, 255, 255), width=3)
    if mid is not None:                               # the other half is the mirror: not drawn
        alpha = np.array(wire)[:, :, 3]
        alpha[:, : int(mid) - 1] = 0
        wire.putalpha(Image.fromarray(alpha))
        tops = [min(q[1] for q in st["points"]) for st in strokes]
        ImageDraw.Draw(wire).line([(mid, min(tops)), (mid, photo.size[1] * 0.75)], fill=(255, 255, 255, 200), width=2)
    out = os.path.join(IMAGES, breed_id, "imagined")
    os.makedirs(out, exist_ok=True)
    if chains:                                        # bones_from_photo.py places the rig from these (photo pixels)
        bones = {n: [list(map(float, pts[i])), list(map(float, pts[i + 1]))] for names, pts in chains for i, n in enumerate(names)}
        if "eye.L" in marks:
            bones["_eye.L"] = list(map(float, marks["eye.L"]))
        outline = np.concatenate([np.asarray(st["points"], float) for st in strokes])
        bones["_bbox"] = [float(v) for v in (*outline.min(axis=0), *outline.max(axis=0))]
        json.dump(bones, open(os.path.join(out, f"{view}_bones.json"), "w"), indent=1)
    wire.save(os.path.join(out, f"{view}_wire.png"))
    shown = photo.copy()
    shown.alpha_composite(Image.eval(wire, lambda v: v))
    shown.convert("RGB").save(os.path.join(out, f"{view}.png"))
    return counts


def main(argv):
    breed_id, views = argv[0], argv[1:]
    drawing = json.load(open(os.path.join(IMAGES, breed_id, "drawing.json")))
    marks = json.load(open(os.path.join(IMAGES, breed_id, "landmarks.json")))
    for view in views or [v for v in drawing if not v.startswith("_") and drawing[v]]:
        print(f"{breed_id}/{view}: quads per part {imagine(breed_id, view, drawing[view], marks.get(view, {}))}")


if __name__ == "__main__":
    main(sys.argv[1:])

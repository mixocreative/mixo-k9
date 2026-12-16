"""Fit the shared K9 skeleton (a `<Breed>_rig` made for the old generated body) to an owner's hand-built cage. numpy only.

Why: the owner rebuilds the whole dog by hand (D-HANDWORK-1); the old body's joints sat outside the rebuilt legs and
head ("all bone were wrong", 2026-12-16). Every dog keeps the same bones (owner's rule); only where they sit changes.

How (rig space = cage space, mm, the dog faces -y, stands on z = 0, symmetric about x = 0):
  - legs: the four legs are found as the cage's vertex columns near the ground (one per x side and front / back half);
    each leg's axis is the chain of slice centres from the floor up to the belly. A leg joint keeps its height ratio
    on the old leg (paw = 0, top joint = 1) and sits on that axis (the top joint at the axis' top, old ratio of height);
  - along the body (y): piecewise linear through four landmarks found on both bodies: nose tip, front legs, hind legs,
    tail tip. A bounding-box map put the Dachshund's hind legs 140 mm forward of the owner's (first try, 2026-12-16);
    the head chain is not on this map (step 3: the head's own box, found from the ear roots and the chin);
  - spine, neck, tail, pelvis (midline): z between the midline's underside and top at that y (SPINE_HEIGHT up from the
    underside), x = 0;
  - head bones (head tail, snout, jaw, tongue, eyes, lids, ears): the old head's box mapped onto the cage's head box.
Traps:
  - Slicing along a bone's own direction (the first try) let the slab catch legs and ears, and the spine sank into the
    chest (spine.02 at z 80 on a back at 250). Every slice here is along a fixed axis, on midline or one-leg vertices.
  - Connected bones' tails are their child's head; a leaf keeps its mapped vector.
"""
import numpy as np

CENTRE = ("root", "pelvis", "spine", "neck", "head", "snout", "jaw", "tongue", "tail")
HEAD_BONES = ("snout", "jaw", "tongue", "eye", "eyelid", "ear")
FRONT = ("scapula", "upper_arm", "forearm", "front_pastern", "front_paw")
HIND = ("thigh", "shin", "hind_pastern", "hind_paw")
MIDLINE_MM = 8.0       # |x| below this is the midline
SLICE_MM = 6.0         # half thickness of a slice
LEG_FOOT_MM = 25.0     # vertices below this height find the four feet
EAR_WIDE = 0.85       # share of the head end's widest |x| that counts as ear
SPINE_HEIGHT = 0.6     # spine / neck / tail joints: this share of the way from the midline's underside to its top


def midline_span(co, y):
    """(underside z, top z) of the cage's midline at length y, or None where the midline is not there."""
    near = co[(np.abs(co[:, 1] - y) < SLICE_MM) & (np.abs(co[:, 0]) < MIDLINE_MM)]
    return (float(near[:, 2].min()), float(near[:, 2].max())) if len(near) >= 2 else None


def feet(co):
    """{'front': y, 'hind': y, 'xF': x, 'xH': x} of the left feet (x > 0): low vertices split at their y gap."""
    low = co[(co[:, 2] < LEG_FOOT_MM) & (co[:, 0] > 0)]
    ys = np.sort(low[:, 1])
    cut = ys[np.argmax(np.diff(ys))] + 0.5 * np.max(np.diff(ys))   # the widest gap between front and hind feet
    front, hind = low[low[:, 1] < cut], low[low[:, 1] >= cut]
    return {"front": float(front[:, 1].mean()), "hind": float(hind[:, 1].mean()),
            "xF": float(front[:, 0].mean()), "xH": float(hind[:, 0].mean()), "cut": float(cut)}


def leg_axis(co, foot_y, foot_x, top_z):
    """[(z, x, y)] slice centres of one left leg from the floor up to top_z, following the leg as it leans."""
    out, x, y = [], foot_x, foot_y
    for z in np.arange(4.0, top_z, 8.0):
        s = co[(np.abs(co[:, 2] - z) < SLICE_MM) & (co[:, 0] > 0) & (np.hypot(co[:, 0] - x, co[:, 1] - y) < 45.0)]
        if len(s) < 3:
            break
        x, y = float(s[:, 0].mean()), float(s[:, 1].mean())
        out.append((z, x, y))
    return out


def ear_root_y(co, front_y):
    """y of the owner's ear root: the top of the widest vertices (|x| over EAR_WIDE of the most) ahead of the hind half.
    Why the ears: they mark the skull's back on every dog; nose-to-front-feet alone put the Dachshund's head joint
    behind its front legs (y -57 on legs at -138), because the old body's neck was a different length."""
    ahead = co[co[:, 1] < front_y + 60.0]
    wide = ahead[np.abs(ahead[:, 0]) > EAR_WIDE * np.abs(ahead[:, 0]).max()]
    return float(wide[np.argmax(wide[:, 2]), 1])


def on_axis(axis, z):
    zs = [a[0] for a in axis]
    return float(np.interp(z, zs, [a[1] for a in axis])), float(np.interp(z, zs, [a[2] for a in axis]))


def paw_tip(co, h):
    """The paw bone's tail: the front-most low vertex of that foot (within 50 mm, same x side), at 3 mm up."""
    foot = co[(co[:, 2] < LEG_FOOT_MM) & (np.sign(co[:, 0]) == np.sign(h[0])) & (np.hypot(co[:, 0] - h[0], co[:, 1] - h[1]) < 50.0)]
    tip = foot[np.argmin(foot[:, 1])] if len(foot) else h + np.array([0.0, -30.0, 0.0])
    return np.array([h[0], tip[1], 3.0])


def y_map(old_marks, new_marks):
    """Piecewise linear y through matching landmark lists (each sorted the same way), straight beyond the ends."""
    o, n = np.array(old_marks, float), np.array(new_marks, float)
    order = np.argsort(o)
    o, n = o[order], n[order]

    def apply(y):
        if y <= o[0]:
            return n[0] + (y - o[0]) * (n[1] - n[0]) / (o[1] - o[0])
        if y >= o[-1]:
            return n[-1] + (y - o[-1]) * (n[-1] - n[-2]) / (o[-1] - o[-2])
        return float(np.interp(y, o, n))
    return apply


def box_map(src, dst):
    (slo, shi), (dlo, dhi) = src, dst
    scale = (dhi - dlo) / np.maximum(shi - slo, 1e-6)

    def apply(p):
        q = dlo + (np.asarray(p, float) - slo) * scale
        q[0] = p[0] * scale[0]
        return q
    return apply


def fit(edit_bones, cage_co, old_co, old_head_co):
    """Move `edit_bones` (rig space) onto the cage. cage_co / old_co: (n, 3) vertex positions in rig space; old_head_co:
    the old body's head vertices. Returns {bone: (head, tail)} as set."""
    co, oc = np.asarray(cage_co, float), np.asarray(old_co, float)
    old = {b.name: (np.array(b.head, float), np.array(b.tail, float)) for b in edit_bones}
    nf, of = feet(co), feet(oc)
    ymap = y_map([oc[:, 1].min(), of["front"], of["hind"], oc[:, 1].max()],
                 [co[:, 1].min(), nf["front"], nf["hind"], co[:, 1].max()])
    new = {}
    # 1. the midline chain: y mapped, z between the midline's underside and top
    for n, (h, t) in old.items():
        if n.split(".")[0] in CENTRE and n not in ("snout", "jaw") and not n.startswith("tongue"):
            p = np.array([0.0, ymap(h[1]), h[2]])
            span = midline_span(co, p[1])
            if span and n != "root":
                p[2] = span[0] + SPINE_HEIGHT * (span[1] - span[0])
            new[n] = p
    # 2. the legs (left; right mirrored at the end)
    for chain, side in ((FRONT, "F"), (HIND, "H")):
        names = [f"{c}.L" for c in chain]
        top, foot = old[names[0]][0], old[names[-1]][0]
        foot_y, foot_x = nf["front" if side == "F" else "hind"], nf["x" + side]
        span = midline_span(co, foot_y) or (top[2], top[2])
        axis = leg_axis(co, foot_y, foot_x, span[0])
        top_z = span[0] + 0.5 * (span[1] - span[0])                       # the top joint: half way up the torso
        for n in names:
            ratio = (old[n][0][2] - foot[2]) / max(top[2] - foot[2], 1e-6)  # 0 at the paw, 1 at the top joint
            z = max(ratio * top_z, 2.0)
            x, y = on_axis(axis, min(z, axis[-1][0])) if axis else (foot_x, foot_y)
            new[n] = np.array([x, y, z])
    # 3. the head: the old head's box onto the cage's head (ahead of the ear roots, above the chin, ears left out),
    #    the head joint included; the neck joints then spaced between spine.04 and it in the old proportions.
    #    Why not the y landmarks: the owner's Dachshund holds its neck upright, its ear roots above the front feet, and
    #    no front-to-back map can put a skull above the feet that the old body had ahead of them.
    ear_y = ear_root_y(co, nf["front"])
    chin_z = float(co[(co[:, 1] < ear_y - 40.0) & (np.abs(co[:, 0]) < MIDLINE_MM), 2].min())
    cage_head = co[(co[:, 1] < ear_y + 30.0) & (co[:, 2] > chin_z - 5.0) & (np.abs(co[:, 0]) < EAR_WIDE * np.abs(co[:, 0]).max())]
    hmap = box_map((old_head_co.min(axis=0), old_head_co.max(axis=0)), (cage_head.min(axis=0), cage_head.max(axis=0)))
    for n, (h, t) in old.items():
        if n.startswith(HEAD_BONES) or n == "head":
            new[n] = hmap(h)
    back = cage_head[cage_head[:, 1] > ear_y - 15.0]                # the skull's back: the head joint sits in it
    new["head"] = np.array([0.0, ear_y + 10.0, 0.5 * (chin_z + float(back[:, 2].max()))])
    chain = ["spine.04", "neck.01", "neck.02", "head"]
    run = np.cumsum([0.0] + [np.linalg.norm(old[b][0] - old[a][0]) for a, b in zip(chain, chain[1:])])
    for n, share in zip(chain[1:-1], run[1:-1] / run[-1]):
        new[n] = new["spine.04"] + (new["head"] - new["spine.04"]) * share
    flip = np.array([-1.0, 1.0, 1.0])
    for n in old:
        if n.endswith(".R") and n[:-2] + ".L" in new:
            new[n] = new[n[:-2] + ".L"] * flip
    # 4. tails: connected -> child's head; leaf -> head bones by hmap, the rest keep the old vector
    out = {}
    for b in edit_bones:
        h = new[b.name]
        kids = [c for c in b.children if c.use_connect and c.name in new]
        if kids:
            t = new[kids[0].name]
        elif b.name.startswith(HEAD_BONES) or b.name == "head":
            t = hmap(old[b.name][1])
        elif b.name.endswith("_paw.L") or b.name.endswith("_paw.R"):
            t = paw_tip(co, h)
        else:
            t = h + (old[b.name][1] - old[b.name][0])
        out[b.name] = (h, np.asarray(t, float))
    # 5. symmetry: centre bones on x = 0, .R the mirror of .L
    for n in list(out):
        if n.endswith(".R") and n[:-2] + ".L" in out:
            h, t = out[n[:-2] + ".L"]
            out[n] = (h * flip, t * flip)
        elif n.split(".")[0] in CENTRE:
            out[n][0][0] = out[n][1][0] = 0.0
    for b in edit_bones:
        h, t = out[b.name]
        b.head, b.tail = h.tolist(), t.tolist()
    return out

"""Weight clean-up pass after the rig chain: makes every cage vertex fully owned and smooths the joints.
Run: blender -b <in.blend> --python blender/paint_weights.py -- <Breed> <out.blend>
Fixes found by measuring edge stretch in the test poses (owner, 2026-12-17: 'u fucking paint it'):
  1. weights summing below 1: Blender leaves the missing share at rest, so the skin tears (sums of 0.1 were seen);
  2. tail bones owning the body under the tail root (anus area went 100% tail.02);
  3. haunch/breast helpers: their bone-heat weight goes to limb + body half each (held still, it tore the skin; as a
     raw band, it creased at the band's edge), then share_with_helpers gives each the middle of the limb-body blend;
  4. hard steps between bones: a few rounds of neighbour averaging over the body, legs and tail root.
  5. tail weight smoothed back onto the rump: re-trimmed after smoothing, fading in across the tail root.
Head, ears, jaw, eyes and tongue weights are not smoothed (tuned separately); only the ear roots are re-blended:
neck weight there goes to the head and the head-to-ear step is spread over a few rings."""
import bpy, numpy as np, sys

TAIL_TUBE_MM = 16.0        # a tail bone owns only points this close to the tail chain
SMOOTH_ROUNDS = 6
SMOOTH_SHARE = 0.5
KEEP = ("head", "jaw", "ear.", "eye", "tongue", "lid")   # groups this pass never smooths


def deform_groups(cage, rig):
    return [g for g in cage.vertex_groups if g.name in rig.data.bones and rig.data.bones[g.name].use_deform]


def weight_matrix(cage, groups):
    idx = {g.index: k for k, g in enumerate(groups)}
    W = np.zeros((len(cage.data.vertices), len(groups)))
    for v in cage.data.vertices:
        for g in v.groups:
            if g.group in idx:
                W[v.index, idx[g.group]] = g.weight
    return W


def write_matrix(cage, groups, W, rows):
    for k, g in enumerate(groups):
        for i in rows:
            w = float(W[i, k])
            if w > 1e-4:
                g.add([int(i)], w, "REPLACE")
            else:
                g.remove([int(i)])


def tail_tube(rig, co, to_cage):
    names = [b.name for b in rig.data.bones if b.name.startswith("tail.")]
    pts = [np.array((to_cage @ rig.data.bones[n].head_local)[:]) for n in names] + \
          [np.array((to_cage @ rig.data.bones[names[-1]].tail_local)[:])]
    r, seg = np.full(len(co), np.inf), np.zeros(len(co), int)
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        d = b - a
        t = np.clip((co - a) @ d / (d @ d), 0, 1)
        rk = np.linalg.norm(co - (a + t[:, None] * d), axis=1)
        seg[rk < r], r = k, np.minimum(r, rk)
    # TRAP: only the root (first two bones) is trimmed; past the last bone's tail the tip skin is far from the
    # chain too, and trimming it there handed the tail tip to the pelvis (a flat fin in walk).
    return names, (r > TAIL_TUBE_MM) & (seg < 2)


TAIL_FADE = (-0.6, 0.5)   # along tail.01 (0 = its head, 1 = its tail): pelvis-to-tail blend runs between these
TAIL_FADE_R_MM = (24.0, 44.0)   # skin this close to the tail.01 line is re-split in full, fading to none at the second
TAIL_HELPER = "tail_root"  # half-turn twin of tail.01 (bones_from_photo --anatomy); owns the middle of the ramp


# helper: (limb, body). export_pose_demo FOLLOW turns each helper halfway between the two.
HELPER_SEAMS = {f"{h}.{s}": (f"{limb}.{s}", body) for s in ("L", "R")
                for h, limb, body in (("breast", "upper_arm", "spine.04"), ("haunch", "thigh", "pelvis"))}


def share_with_helpers(W, gi, co):
    """Where a limb and its body bone share a point, the helper takes the middle of that blend: limb share k runs
    body -> helper -> limb as k goes 0 -> .5 -> 1. The helper turns halfway, so the armpit and groin bend in two half
    steps instead of the straight-line blend that shrinks them; the split is continuous, so it adds no edge (a raw
    heat band creased at its rim). Owner, 2026-12-17: the chest and butt bones 'fail to affect'."""
    for helper, (limb, body) in HELPER_SEAMS.items():
        if not {helper, limb, body} <= gi.keys():
            continue
        side = co[:, 0] > 0 if helper.endswith(".L") else co[:, 0] < 0
        a, b = W[:, gi[limb]], W[:, gi[body]]
        pool = a + b
        rows = side & (a > 1e-3) & (b > 1e-3)
        k = np.where(pool > 0, a / np.maximum(pool, 1e-9), 0)
        W[rows, gi[helper]] += (pool * (1 - np.abs(2 * k - 1)))[rows]
        W[rows, gi[limb]] = (pool * np.clip(2 * k - 1, 0, 1))[rows]
        W[rows, gi[body]] = (pool * np.clip(1 - 2 * k, 0, 1))[rows]


def fade_tail_root(W, gi, rig, co, to_cage):
    """Pelvis and tail share the root skin on a smooth ramp, both ways. TRAP: only taking tail weight off the rump
    left the top of the root jumping from 91% pelvis to 75% tail between two rings 16 mm apart, and in sit the
    skin folded on that one edge ('tail still tear off the butt', owner, 2026-12-17). Within the root, the
    pelvis+tail pool is re-split so the tail share follows a smoothstep along tail.01, spread over three rings."""
    b = rig.data.bones["tail.01"]
    a, e = np.array((to_cage @ b.head_local)[:]), np.array((to_cage @ b.tail_local)[:])
    axis = e - a
    t = (co - a) @ axis / (axis @ axis)
    r = np.linalg.norm((co - a) - np.outer(t, axis), axis=1)
    keep = np.clip((t - TAIL_FADE[0]) / (TAIL_FADE[1] - TAIL_FADE[0]), 0, 1)
    keep = keep * keep * (3 - 2 * keep)   # smoothstep: no crease where the ramp starts or ends
    tails = [gi[n] for n in gi if n.startswith("tail.")]
    # TRAP: a hard radius edge left a step between re-split and untouched skin, seen as fins beside the root
    reach = np.clip((TAIL_FADE_R_MM[1] - r) / (TAIL_FADE_R_MM[1] - TAIL_FADE_R_MM[0]), 0, 1)
    root = (reach > 0) & (t > TAIL_FADE[0]) & (t < TAIL_FADE[1])
    before = W.copy()
    tail_sum = W[:, tails].sum(axis=1)
    helper = gi.get(TAIL_HELPER)
    pool = W[:, gi["pelvis"]] + tail_sum + (W[:, helper] if helper is not None else 0)
    # pelvis -> tail_root -> tail: each neighbour pair differs by half the tail's turn, so a linear blend between them
    # keeps the skin on the arc instead of cutting the corner (the pinch). Without the helper: pelvis -> tail.
    if helper is None:
        mid, want = np.zeros(len(co)), keep * pool
    else:
        mid = (1 - np.abs(2 * keep - 1)) * pool
        want = np.clip(2 * keep - 1, 0, 1) * pool
    for i in np.where(root)[0]:
        if tail_sum[i] > 1e-6:
            W[i, tails] *= want[i] / tail_sum[i]
        else:
            W[i, gi["tail.01"]] = want[i]
        if helper is not None:
            W[i, helper] = mid[i]
        W[i, gi["pelvis"]] = pool[i] - want[i] - mid[i]
        W[i] = reach[i] * W[i] + (1 - reach[i]) * before[i]


EAR_ROOT_ROUNDS = 4   # rings of head-to-ear blend at each ear root


def blend_ear_roots(W, gi, E):
    """Ear roots move with the head and fade into the ear over a few rings. Two faults it fixes (owner screenshots,
    2026-12-17): neck.02 owned part of the ear root, so turning the head tore the skin there; and the step from head
    to ear.01 was one ring, so lifting an ear creased the skull above it."""
    head = gi["head"]
    for side in ("L", "R"):
        ear = gi.get(f"ear.01.{side}")
        if ear is None:
            continue
        root = W[:, ear] > 0.01
        for n, k in gi.items():   # the root is head skin, not neck
            if n.startswith("neck"):
                W[root, head] += W[root, k]
                W[root, k] = 0
        band = root.copy()   # the root plus one ring of head around it
        band[E[root[E[:, 0]], 1]] = True
        band[E[root[E[:, 1]], 0]] = True
        band &= (W[:, head] + W[:, ear]) > 0.9   # leave ear.02 flap and other bones' rows as they are
        pair = W[:, head] + W[:, ear]
        t = np.where(pair > 0, W[:, ear] / np.maximum(pair, 1e-9), 0)
        for _ in range(EAR_ROOT_ROUNDS):
            S = np.zeros(len(t)); n = np.zeros(len(t))
            np.add.at(S, E[:, 0], t[E[:, 1]]); np.add.at(n, E[:, 0], 1)
            np.add.at(S, E[:, 1], t[E[:, 0]]); np.add.at(n, E[:, 1], 1)
            t = np.where(band, 0.5 * t + 0.5 * S / np.maximum(n, 1), t)
        W[band, ear] = pair[band] * t[band]
        W[band, head] = pair[band] * (1 - t[band])


def main():
    breed, out = sys.argv[sys.argv.index("--") + 1:][:2]
    rig, cage = bpy.data.objects[f"{breed}_rig"], bpy.data.objects[f"{breed}_cage"]
    me = cage.data
    to_cage = cage.matrix_world.inverted() @ rig.matrix_world
    co = np.array([v.co[:] for v in me.vertices])
    if TAIL_HELPER in rig.data.bones and TAIL_HELPER not in cage.vertex_groups:   # heat may have left it no group
        cage.vertex_groups.new(name=TAIL_HELPER)
    groups = deform_groups(cage, rig)
    gi = {g.name: k for k, g in enumerate(groups)}
    W = weight_matrix(cage, groups)
    if TAIL_HELPER in gi:   # its bone-heat share (it sits on tail.01) goes to tail.01; fade_tail_root sets it afresh
        W[:, gi["tail.01"]] += W[:, gi[TAIL_HELPER]]
        W[:, gi[TAIL_HELPER]] = 0
    before_low = int((W.sum(1) < 0.99).sum())
    # 3. helpers: half to the limb, half to the body bone
    for side in ("L", "R"):
        for helper, limb, body in ((f"haunch.{side}", f"thigh.{side}", "pelvis"), (f"breast.{side}", f"upper_arm.{side}", "spine.04")):
            if helper in gi:
                h = W[:, gi[helper]].copy()
                W[:, gi[limb]] += h / 2
                W[:, gi[body]] += h / 2
                W[:, gi[helper]] = 0
    # 2. tail bones keep only the tail tube; the rest goes to pelvis
    tails, outside = tail_tube(rig, co, to_cage)
    for n in tails:
        W[outside, gi["pelvis"]] += W[outside, gi[n]]
        W[outside, gi[n]] = 0
    # 4. neighbour averaging on body groups only
    keep_cols = [k for k, g in enumerate(groups) if g.name.startswith(KEEP)]
    keep_rows = W[:, keep_cols].sum(1) > 0.02 if keep_cols else np.zeros(len(co), bool)
    # TRAP: smoothing alone let forearm weight creep onto the belly behind the elbow (the 'breast moves with the
    # leg' fault again); leg bones keep only the skin they already owned
    LIMB = ("upper_arm", "forearm", "front_pastern", "front_paw", "thigh", "shin", "hind_pastern", "hind_paw")
    limb_cols = [k for k, g in enumerate(groups) if g.name.startswith(LIMB)]
    support = W[:, limb_cols] > 0
    E = np.array([e.vertices[:] for e in me.edges])
    deg = np.bincount(E.ravel(), minlength=len(co)).astype(float)
    for _ in range(SMOOTH_ROUNDS):
        S = np.zeros_like(W)
        np.add.at(S, E[:, 0], W[E[:, 1]])
        np.add.at(S, E[:, 1], W[E[:, 0]])
        avg = S / np.maximum(deg, 1)[:, None]
        Wn = (1 - SMOOTH_SHARE) * W + SMOOTH_SHARE * avg
        W[~keep_rows] = Wn[~keep_rows]
        W[:, limb_cols] *= support
        # cross-side: a left bone never owns right-side points and back
        for k, g in enumerate(groups):
            if g.name.endswith(".L"):
                W[co[:, 0] < -2, k] = 0
            elif g.name.endswith(".R"):
                W[co[:, 0] > 2, k] = 0
    fade_tail_root(W, gi, rig, co, to_cage)
    share_with_helpers(W, gi, co)
    blend_ear_roots(W, gi, E)
    # 1. every vertex fully owned
    W[W < 0.01] = 0
    s = W.sum(1)
    empty = s < 1e-6
    W[empty, gi["spine.01"] if "spine.01" in gi else 0] = 1
    W /= W.sum(1, keepdims=True)
    write_matrix(cage, groups, W, range(len(co)))
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print("PAINT_WEIGHTS", {"breed": breed, "out": out, "low_sum_before": before_low,
                            "tail_points": int((~outside).sum()), "smoothed": int((~keep_rows).sum())})


if __name__ == "__main__":
    main()

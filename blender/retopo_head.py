"""RETOPO HEAD - plan step R1 (DECISIONS D-HEAD-RETOPO): a breed's HEAD retopologised from its own raw multiview
target as an all-quad, low-poly cage, welded on the fitted v2 body's neck ring. Likeness first: no rig, no eye or
mouth opening yet (R2, R3).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <fitted.blend> --python blender/retopo_head.py -- "<Breed>" --out <r1.blend> [--n 10] [--neck 396]
      e.g. B .tmp/step4b/fbF.blend --python blender/retopo_head.py -- "French Bulldog" --out S:/.../french-bulldog_r1.blend
      Prints one JSON line (the gates); saves <r1.blend> (compressed): the input file plus `<Breed>_r1`, the cut
      body + new head + ears with a Subdivision (level 2), for reference/photo_sheet.py --show "<Breed>_r1".

What it does (one function each):
  1. cut_body: the fitted v2 body (make_dog_v2.py) is cut at its neck ring (`--neck`: the first vertex of a
     24-vertex tube ring, cage_v2 order); the head side (head, face, eyeballs, tongue, ear parts) is dropped.
  2. box_layout: a quad box (retopo_v2.box_grid) over the head's bounding box, its front face an orthographic front
     view of the face. Its back face's 6 x 6 middle quads at the ring's height are cut out: the hole's 24-vertex
     rim pairs with the neck ring slot by slot. Each eye gets a 3 x 2 patch on the front face at the eye's x, z
     (the fitted dog's eyeball, laid on the target), inset twice (retopo_v2.inset): the rings R2 opens the eye along.
  3. seed + lay_head: each box vertex cast straight in along its face's normal onto the target's head (the
     target's faces ahead of the neck ring's plane, ears left out), then rounds of relax-and-project; the rim sits
     on the body ring.
  4. fit_limit + untangle: the cage moved until its SUBDIVIDED surface lies on the target both ways (Blender's
     Catmull-Clark keeps the cage's vertices first, in order); folds left are evened out. add_detail then lays the
     target's wrinkles on a Multires (level 2), never on the cage.
  5. build_ear: each ear its own closed piece sunk into the crown (the plan allows ears overlapping the head):
     rings across the ear's long axis from the target's own ear cloud (region.ear-own.L), front from the cloud,
     back pushed out to the 80 mm print rule; the right ear is the left's mirror.
  6. gates: self-crossings (subdivided; ears against the head are the allowed overlap), watertight after the weld,
     symmetry, distance to the target (head skin and ears), ear thickness at an 80 mm print, quad counts.
Traps:
  - The target is not symmetric; every round ends in retopo_v2.symmetrize, so the head is exactly mirrored.
  - Closest-point projection pulls a vertex onto whatever is nearest, the ear's root rim included: the crown under
    each ear is bridged by the relax (it is hidden inside the ear piece's root).
  - The body keeps its cage positions: its Multires detail is not carried onto the r1 object (Subdivision only).
"""
import argparse
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("retopo_v2", os.path.join(HERE, "retopo_v2.py"))
rv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rv)

HEAD_PIECES = (2, 4, 5, 6, 7)      # k9_piece of make_dog_v2's body: head, face, eyeballs, tongue, ear parts
NECK_N = 24                        # the v2 tube's ring count (cage_v2.N): the hole's rim must match it
HOLE = 6                           # the neck hole: HOLE x HOLE quads, rim 4 * HOLE = NECK_N
BUNCH = (1.35, 1.0, 1.25)          # box_grid spacing power per axis: x and z packed to the face's middle
EYE_PATCH = (3, 2)                 # quads across x up of an eye's patch on the box's front face: a 10-vertex rim
EYE_INSETS = (0.3, 0.35)           # each inset's share of the way to the patch middle (orbit ring, then lid ring)
RELAX_ROUNDS = 30
RELAX = 0.5
FIT_ROUNDS = 25
MISS_SMOOTH = 2                    # fit_limit: neighbour averages of the move field per round
MISS_CAP = 3.0                     # fit_limit: mm a vertex may move per round
UNTANGLE_ROUNDS = 30
DETAIL_REACH = 6.0                 # add_detail: mm along the normal a detail point looks for the target
DETAIL_FADE = 15.0                 # add_detail: mm ahead of the neck ring over which the detail fades in
DETAIL_ROUNDS = 8
TANGENT_RELAX = 0.2                # fit_limit: share of the along-surface Laplacian per round (keeps quads even)
FIT_STEP = 0.9
LEVELS = 2
PRINT_HEIGHT = 80.0                # mm: the print the ear rule is held at (make_dog.PRINT_HEIGHT)
EAR_FLAP_MIN, EAR_ROOT_MIN = 2.5, 4.0   # mm at 80 mm (make_dog.EAR_FLAP_MIN / EAR_ROOT_MIN, D-EAR-1)
EAR_ROWS, EAR_COLS = 7, 4          # an ear piece: 7 rings of 8, both ends pinched shut: 54 quads (budget 112 both)
EAR_SINK = 16.0                    # mm the ear piece runs on below its lowest ear row, into the crown (8 left its outer corner floating over the sloping skull)
EAR_THIN = 1.8                     # thin_ears: skin thinner than this x the tagged ear's median thickness is ear
EAR_WIDEN = 0.08                   # build_ear: each rim this share of the width outside the cloud's edge
EAR_LOW = 20                       # build_ear: percentile of the ear cloud (along its axis) the piece starts from
EAR_ROOT_ZONE = 0.45                # share of the ear's height (from its lowest) that is its root: held to EAR_ROOT_MIN, measured as root
EAR_MARGIN = 1.15                  # cage thickness over the rule: subdivision thins the flat tube's middle


def coords(mesh, attr="co"):
    a = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get(attr, a)
    return a.reshape(-1, 3)


def group_mask(obj, name):
    g = obj.vertex_groups.get(name)
    m = np.zeros(len(obj.data.vertices), bool)
    if g:
        for v in obj.data.vertices:
            for e in v.groups:
                if e.group == g.index and e.weight > 0.5:
                    m[v.index] = True
    return m


def triangles(mesh):
    mesh.calc_loop_triangles()
    t = np.empty(len(mesh.loop_triangles) * 3, int)
    mesh.loop_triangles.foreach_get("vertices", t)
    return t.reshape(-1, 3)


def neck_ring(points, edges, first):
    """The neck ring's vertex ids (cage order) and its plane (centre, unit normal toward the head)."""
    ring = np.arange(first, first + NECK_N)
    for i in range(NECK_N):
        a, b = ring[i], ring[(i + 1) % NECK_N]
        if (min(a, b), max(a, b)) not in edges:
            raise SystemExit(f"--neck {first}: vertices {a}-{b} are not an edge; not a {NECK_N}-vertex tube ring")
    c = points[ring].mean(0)
    n = np.linalg.svd(points[ring] - c)[2][2]
    return ring, c, (n if n[1] < 0 else -n)      # the head is toward -Y (nose)


def cut_body(body, ring):
    """(points, quads) of the body behind the neck ring: faces reached from the rump without crossing the ring."""
    me = body.data
    pts = coords(me)
    quads = np.array([p.vertices[:] for p in me.polygons])
    if quads.ndim != 2 or quads.shape[1] != 4:
        raise SystemExit("the fitted body is not all quads")
    piece = np.array([d.value for d in me.attributes["k9_piece"].data])
    ring_edges = {(min(a, b), max(a, b)) for a, b in zip(ring, np.roll(ring, -1))}
    by_edge = rv.edge_faces(quads)
    start = int(np.argmax(pts[quads].mean(1)[:, 1]))
    seen, todo = {start}, [start]
    while todo:
        f = todo.pop()
        q = quads[f].tolist()
        for a, b in zip(q, q[1:] + q[:1]):
            e = (min(a, b), max(a, b))
            if e in ring_edges:
                continue
            for g in by_edge[e]:
                if g not in seen:
                    seen.add(g)
                    todo.append(g)
    keep = np.zeros(len(quads), bool)
    keep[list(seen)] = True
    if np.isin(piece[keep], HEAD_PIECES).any():
        raise SystemExit("cut_body: the kept body reaches a head piece: the ring does not close off the head")
    if np.isin(piece[~keep], (1, 8)).any():
        raise SystemExit("cut_body: leg or tail faces lie ahead of the neck ring: pick a ring further back")
    p2, q2, new = rv.cut(pts, quads, np.nonzero(~keep)[0])
    return p2, q2, new[ring]


def thin_ears(target, tp, seeds, ahead):
    """Each ear's whole flap: the tagged ear (region.ear-own, cut flat above the crown) grown over the target's
    edges through every vertex whose skin is thin (a ray straight in leaves the far side within EAR_THIN times
    the tagged ear's median thickness). Why: a bat ear runs down the skull's side below the tag's cut, and that
    strip, left in the head's skin, stood up as a wall on the crown. The skull is thick, so the growth stops at
    the ear's root. Returns ({side: vertex mask}, the junction mask: skull vertices next to an ear)."""
    me = target.data
    tree = BVHTree.FromPolygons([tuple(p) for p in tp], triangles(me).tolist())
    normals = coords(me, "normal")
    near = ahead & (tp[:, 2] > np.percentile(tp[ahead, 2], 40))
    thick = np.full(len(tp), np.inf)
    for i in np.nonzero(near)[0]:
        hit = tree.ray_cast(Vector(tp[i] - normals[i] * 0.05), Vector(-normals[i]), 60.0)
        if hit[0] is not None:
            thick[i] = hit[3]
    edges = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    nb = [[] for _ in range(len(tp))]
    for a, b in edges:
        nb[a].append(b)
        nb[b].append(a)
    limit = EAR_THIN * np.median(np.concatenate([thick[m & np.isfinite(thick)] for m in seeds.values()]))
    out, junction = {}, np.zeros(len(tp), bool)
    for side, m in seeds.items():
        grown = m.copy()
        todo = list(np.nonzero(m)[0])
        while todo:
            i = todo.pop()
            for j in nb[i]:
                if not grown[j]:
                    if thick[j] < limit:
                        grown[j] = True
                        todo.append(j)
                    else:
                        junction[j] = True
        out[side] = grown
    return out, junction, float(limit)


def head_target(target, c, n):
    """BVH trees of the target's head skin (ahead of the neck plane, no ear) and of each ear, and their points."""
    me = target.data
    tp = coords(me)
    tris = triangles(me)
    ahead = (tp - c) @ n > 0
    ear, junction, limit = thin_ears(target, tp, {s: group_mask(target, f"region.ear-own.{s}") for s in "LR"}, ahead)
    any_ear = ear["L"] | ear["R"]
    skin = tris[ahead[tris].all(1) & ~any_ear[tris].any(1)]
    out = {"skin": BVHTree.FromPolygons([tuple(p) for p in tp], skin.tolist()), "earThinMm": round(limit, 2),
           "skinPoints": tp[np.unique(skin)], "earPoints": {s: tp[ear[s]] for s in "LR"},
           "earRoot": {s: tp[junction & (np.sign(tp[:, 0]) == (1 if s == "L" else -1))] for s in "LR"}}
    for s in "LR":
        out[s] = BVHTree.FromPolygons([tuple(p) for p in tp], tris[ear[s][tris].all(1)].tolist())
    out["seed"] = BVHTree.FromPolygons([tuple(p) for p in tp], tris[ahead[tris].all(1)].tolist())
    out["height"] = float(tp[:, 2].max())
    return out


def box_layout(counts, lo, hi, ring_c, eye):
    """Box topology for the head over its bounding box lo..hi: (seed points (V,3) on the box, quads, mirror,
    hole rim (ordered ids), eye inner rims, face of each vertex). The neck hole is HOLE x HOLE quads on the back
    face (+Y) at the ring's height; each eye a patch on the front face (-Y) at its x, z, inset twice."""
    p, q, cells = rv.box_grid(counts, BUNCH)
    mirror = rv.mirror_map(p)
    to_box = lambda w: 2 * (w - lo) / (hi - lo) - 1
    nx, ny, nz = counts
    zc = to_box(ring_c)[2]
    j0 = int(np.clip(round((zc + 1) / 2 * nz - HOLE / 2), 0, nz - HOLE))
    hole = rv.block(cells, 2, j0, (nx - HOLE) // 2, HOLE, HOLE)        # face 2 is +Y: (u, v) = (z, x)
    e = to_box(eye)
    w, h = EYE_PATCH
    lines = lambda k: (lambda t: np.sign(t) * np.abs(t) ** BUNCH[k])(np.linspace(-1, 1, counts[k] + 1))
    ci, cj = (np.interp(e[k], lines(k), np.arange(counts[k] + 1)) for k in (0, 2))   # the eye's place in front-face cells
    i0 = int(np.clip(round(ci - w / 2), nx // 2, nx - w))               # the left eye's patch stays off the midline
    j0e = int(np.clip(round(cj - h / 2), 0, nz - h))
    left = rv.block(cells, 3, i0, j0e, w, h)                           # face 3 is -Y: (u, v) = (x, z)
    right = rv.mirror_quads(q, left, mirror)
    rims = []
    for region in (left, right):
        for share in EYE_INSETS:
            p, q, inner = rv.inset(p, q, region, share)
        rims.append(inner)
    rim = rv.rim_loop(q, hole)[::-1]                                    # walked from outside the hole: the head's side
    p, q, new = rv.cut(p, q, hole)
    mirror = rv.mirror_map(p)
    return lo + (p + 1) / 2 * (hi - lo), q, mirror, new[rim], [new[r] for r in rims], p


def nearest(tree, pts):
    return np.array([tree.find_nearest(Vector(p))[0] for p in pts])


def seed(box_pts, unit, tree, seed_tree, lo, hi):
    """Each box vertex cast straight in along its box face's normal from outside the box (the front face an
    orthographic front view of the face); a vertex on an edge, on the back face or whose ray misses takes the
    nearest point. `seed_tree` holds the ears too: a ray down through an ear's root would else fall through the
    hole and land on the throat's inside."""
    out = nearest(tree, box_pts)
    reach = float(np.max(hi - lo))
    for k, (p, u) in enumerate(zip(box_pts, unit)):
        on = np.isclose(np.abs(u), 1.0)
        if on.sum() != 1 or (on[1] and u[1] > 0):
            continue
        ax = int(np.nonzero(on)[0][0])
        d = np.zeros(3)
        d[ax] = -np.sign(u[ax])
        hit = seed_tree.ray_cast(Vector(p - d * reach), Vector(d))
        if hit[0] is not None:
            out[k] = hit[0]
    return out


def lay_head(seeds, box_pts, quads, mirror, rim, ring_pts, tree):
    """Head cage points on the target: the seeds, then relax-and-project rounds with the rim on the body ring.
    The rim pairs with the ring by their x, z seen from behind (the back face's rim against the ring)."""
    pts = seeds.copy()
    order = rv.pair_rim(box_pts[rim] * (1, 0, 1), ring_pts * (1, 0, 1))
    rim = rim[order]
    nb = rv.neighbours(quads, len(pts))
    free = np.ones(len(pts), bool)
    free[rim] = False
    for _ in range(RELAX_ROUNDS):
        pts[rim] = ring_pts
        mean = np.array([pts[list(s)].mean(0) for s in nb])
        pts[free] += RELAX * (mean[free] - pts[free])
        pts[free] = nearest(tree, pts[free])
        pts = rv.symmetrize(pts, mirror)
    pts[rim] = ring_pts
    return pts, rim


def ear_frame(cloud, junction):
    """(root centre, a up the ear, b across it (left to right seen from the front), n out of its front).
    The root is the middle of the skull vertices the ear grows from (thin_ears' junction)."""
    root = junction.mean(0)
    tip = cloud[np.argmax(cloud[:, 2])]
    a = (tip - root) / np.linalg.norm(tip - root)
    centred = cloud - cloud.mean(0)
    n = np.linalg.svd(centred - np.outer(centred @ a, a))[2][1]   # least spread across a: the ear's thickness
    n = n - (n @ a) * a
    n /= np.linalg.norm(n)
    if n[1] > 0:                                            # the opening faces forward (-Y)
        n = -n
    return root, a, np.cross(a, n), n


def build_ear(cloud, junction, height):
    """An ear piece (points, quads) from the target's ear cloud (one side). Rows across the ear's long axis;
    per row the cloud's width and, per column, its front (most forward) and back; the back is pushed out so the
    cage keeps the print rule's thickness (more at the root)."""
    root, a, b, n = ear_frame(cloud, junction)
    la, lb, ln = (cloud - root) @ a, (cloud - root) @ b, (cloud - root) @ n
    # low < 0: a bat ear runs down the skull's side below its root's middle; that strip lies ON the skull, and
    # built at print thickness it stood out as a lump on each temple, so the piece starts at EAR_LOW of the cloud
    top, low = la.max(), np.percentile(la, EAR_LOW)
    heights = np.linspace(low - EAR_SINK, top - 1.0, EAR_ROWS)
    half = 0.6 * (heights[1] - heights[0])
    to_dog = height / PRINT_HEIGHT
    rows, leasts = [], []
    for k, h in enumerate(heights):
        sel = np.abs(la - max(h, low)) < (2.0 if k == EAR_ROWS - 1 else max(half, 3.0))   # the tip row: the tip's own width
        b0, b1 = np.percentile(lb[sel], 3), np.percentile(lb[sel], 97)
        inset = -EAR_WIDEN * (b1 - b0)                          # past the cloud's edge: subdivision pulls the rim in
        share = np.clip(((h - low) / (top - low) - EAR_ROOT_ZONE) / 0.25, 0, 1)   # the root rule up to the root zone's top, then eased to the flap's
        least = EAR_MARGIN * to_dog * (EAR_ROOT_MIN + share * (EAR_FLAP_MIN - EAR_ROOT_MIN))
        leasts.append(least)
        front, back = [], []
        for bj in np.linspace(b0 + inset, b1 - inset, EAR_COLS):
            near = sel & (np.abs(lb - bj) < max(0.18 * (b1 - b0), 2.0))
            f, r = (ln[near].max(), ln[near].min()) if near.sum() >= 3 else (ln[sel].max(), ln[sel].min())
            r = min(r, f - least)
            front.append(root + a * h + b * bj + n * f)
            back.append(root + a * h + b * bj + n * r)
        rows.append(front + back[::-1])
    pts = np.array(rows).reshape(-1, 3)
    quads = rv.ear_grid(EAR_ROWS, EAR_COLS)
    return pts, quads, n, np.array(leasts)


def outward(pts, quads):
    """Signed volume > 0 when the quads wind outward."""
    tri = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    return float(np.einsum("ij,ij->i", pts[tri[:, 0]], np.cross(pts[tri[:, 1]], pts[tri[:, 2]])).sum() / 6)


def make_object(name, pts, quads, pieces, src):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [tuple(q) for q in quads.tolist()])
    me.validate()
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))   # flat shading drew the detail as a checkerboard
    attr = me.attributes.new("k9_r1_piece", "INT", "FACE")
    attr.data.foreach_set("value", pieces.astype(np.int32))
    obj = bpy.data.objects.new(name, me)
    for c in src.users_collection:
        c.objects.link(obj)
    obj.matrix_world = src.matrix_world
    md = obj.modifiers.new("Subdivision", "SUBSURF")
    md.levels = md.render_levels = LEVELS
    return obj


def evaluated(obj):
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    pts = coords(me)
    tris = triangles(me)
    piece = np.zeros(len(pts), int)
    face_piece = np.array([d.value for d in me.attributes["k9_r1_piece"].data]) if "k9_r1_piece" in me.attributes else None
    if face_piece is not None:
        for f, p in zip(me.polygons, face_piece):
            piece[list(f.vertices)] = p
    normals = coords(me, "normal")
    ev.to_mesh_clear()
    return pts, tris, piece, normals


def fit_limit(obj, head_ids, ear_ids, mirror_all, tree, skin_points, ears, least_rows):
    """Rounds: every head (ear) cage vertex moves by its subdivided point's miss to the target's head skin (ear),
    averaged with the pull of the target points it is nearest to that the surface misses (both ways: one way
    alone leaves the nose pad and the nose roll inside the cage's smooth surface); then the ear backs are pushed
    out again to their row's least thickness, and the whole is symmetrized."""
    from mathutils import kdtree
    me = obj.data
    nb = rv.neighbours(np.array([p.vertices[:] for p in me.polygons]), len(me.vertices))
    for _ in range(FIT_ROUNDS):
        pts = coords(me)
        full, tris, piece, _n = evaluated(obj)
        sub = full[:len(pts)]
        miss = np.zeros_like(pts)
        miss[head_ids] = nearest(tree, sub[head_ids]) - sub[head_ids]
        surface = BVHTree.FromPolygons([tuple(p) for p in full], tris[np.isin(piece[tris], (0, 1)).all(1)].tolist())
        kd = kdtree.KDTree(len(head_ids))
        for k, i in enumerate(head_ids):
            kd.insert(sub[i], k)
        kd.balance()
        pull, count = np.zeros((len(head_ids), 3)), np.zeros(len(head_ids))
        for t in skin_points:
            s_ = np.array(surface.find_nearest(Vector(t))[0])
            if np.linalg.norm(t - s_) > 0.3:
                k = kd.find(s_)[1]
                pull[k] += t - s_
                count[k] += 1
        has = count > 0
        miss[head_ids[has]] = 0.5 * (miss[head_ids[has]] + pull[has] / count[has, None])
        # The ears are NOT fitted: drawn onto the target's thin ear, front and back met the same skin and the
        # piece folded (60-90 crossings, 0.04 mm at 80 mm); build_ear's cloud sampling and EAR_WIDEN place them.
        # Trap: a raw per-vertex miss runs away where the surface lags its cage (the box's midline edges shot
        # 68 mm out) and folds the eye's inset rings into the socket. So the move field is averaged over
        # neighbours, capped per round, and the head is relaxed along its surface (normal part dropped).
        for _s in range(MISS_SMOOTH):
            miss[head_ids] = 0.5 * miss[head_ids] + 0.5 * np.array([miss[list(nb[i])].mean(0) for i in head_ids])
        size = np.linalg.norm(miss, axis=1)[:, None]
        miss *= np.minimum(1.0, MISS_CAP / np.maximum(size, 1e-9))
        lap = np.array([pts[list(nb[i])].mean(0) for i in head_ids]) - pts[head_ids]
        normal = _n[head_ids] / np.maximum(np.linalg.norm(_n[head_ids], axis=1)[:, None], 1e-9)
        lap -= np.einsum("ij,ij->i", lap, normal)[:, None] * normal
        pts[head_ids] += TANGENT_RELAX * lap
        pts = pts + FIT_STEP * miss
        for s, (ids, n, least) in least_rows.items():
            pts[ids] = keep_thick(pts[ids], n, least)
        pts = rv.symmetrize(pts, mirror_all)
        me.vertices.foreach_set("co", pts.ravel())
        me.update()


def keep_thick(ear_pts, n, least):
    """Ear ring vertices (rows of front then back): each back at least `least[row]` behind its front along n."""
    m = 2 * EAR_COLS
    p = ear_pts.reshape(EAR_ROWS, m, 3).copy()
    for r in range(EAR_ROWS):
        for j in range(EAR_COLS):
            f, k = p[r, j], m - 1 - j
            gap = (f - p[r, k]) @ n
            if gap < least[r]:
                p[r, k] -= n * (least[r] - gap)
    return p.reshape(-1, 3)


def stats(d):
    return [round(float(d.mean()), 3), round(float(np.percentile(d, 95)), 3), round(float(d.max()), 3)]


def crossings(pts, tris, piece, groups):
    """Pairs of subdivided triangles that cut each other and share no vertex, inside each group of pieces."""
    out = {}
    for name, members in groups.items():
        t = tris[np.isin(piece[tris], members).all(1)]
        tree = BVHTree.FromPolygons([tuple(p) for p in pts], t.tolist())
        sets = [set(x) for x in t.tolist()]
        out[name] = sum(1 for i, j in tree.overlap(tree) if i < j and not sets[i] & sets[j])
    return out


def crossing_vertices(pts, tris, piece, members=(0, 1)):
    """Subdivided vertex ids of every triangle pair that cuts each other (sharing no vertex) in `members`."""
    t = tris[np.isin(piece[tris], members).all(1)]
    tree = BVHTree.FromPolygons([tuple(p) for p in pts], t.tolist())
    sets = [set(x) for x in t.tolist()]
    hit = {v for i, j in tree.overlap(tree) if i < j and not sets[i] & sets[j] for v in (*t[i], *t[j])}
    return np.array(sorted(hit), int)


def untangle(obj, head_ids, mirror_all, nb):
    """Where the subdivided skin still crosses itself (an eye's inset rings folded into the socket, the throat's
    fold onto the neck), the head cage vertices nearest the crossing and their neighbours take their neighbours'
    mean, round after round: the fold opens; what it smooths away is the detail's job. Returns rounds used."""
    from mathutils import kdtree
    me = obj.data
    for r in range(UNTANGLE_ROUNDS):
        pts = coords(me)
        full, tris, piece, _n = evaluated(obj)
        bad = crossing_vertices(full, tris, piece)
        if not len(bad):
            return r
        kd = kdtree.KDTree(len(head_ids))
        sub = full[:len(pts)]
        for k, i in enumerate(head_ids):
            kd.insert(sub[i], k)
        kd.balance()
        hit = {head_ids[kd.find(full[v])[1]] for v in bad}
        grow = set(hit)
        for i in hit:
            grow |= nb[i]
        grow = np.array(sorted(grow & set(head_ids.tolist())))
        grow = np.union1d(grow, mirror_all[grow])
        pts[grow] = 0.5 * pts[grow] + 0.5 * np.array([pts[list(nb[i])].mean(0) for i in grow])
        pts = rv.symmetrize(pts, mirror_all)
        me.vertices.foreach_set("co", pts.ravel())
        me.update()
    return UNTANGLE_ROUNDS


def add_detail(obj, tg, ring_c, ring_n):
    """The head's detail as a Multires (level LEVELS) laid on the target, the way the v2 dog keeps the target's
    wrinkles off its loops (D-FIT-2): each subdivided head point moves along its normal to the target's head skin
    (within DETAIL_REACH, faded in over DETAIL_FADE mm ahead of the neck ring); ears and body stay smooth (the
    ears keep the print rule). Where the result crosses itself the move is halved there, round by round.
    Returns {crossingsLeft, halvings}."""
    for md in list(obj.modifiers):
        if md.type == "SUBSURF":
            obj.modifiers.remove(md)
    md = obj.modifiers.new("Multires", "MULTIRES")
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
        for _ in range(LEVELS):
            bpy.ops.object.multires_subdivide(modifier="Multires", mode="CATMULL_CLARK")
    smooth, tris, piece, normals = evaluated(obj)
    normals = normals / np.maximum(np.linalg.norm(normals, axis=1)[:, None], 1e-9)
    fade = np.clip(((smooth - ring_c) @ ring_n) / DETAIL_FADE, 0, 1) * (piece <= 1)
    move = np.zeros_like(smooth)
    for i in np.nonzero(fade > 0)[0]:
        best = None
        for sign in (1, -1):
            hit = tg["skin"].ray_cast(Vector(smooth[i]), Vector(normals[i] * sign), DETAIL_REACH)
            if hit[0] is not None and (best is None or hit[3] < best[1]):
                best = (np.array(hit[0]), hit[3])
        if best is not None:
            move[i] = (best[0] - smooth[i]) * fade[i]
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    edges = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", edges)
    polys = [p.vertices[:] for p in me.polygons]
    ev.to_mesh_clear()
    nb = [[] for _ in range(len(smooth))]
    for a, b in edges.reshape(-1, 2):
        nb[a].append(b)
        nb[b].append(a)
    mirror = mirror_by_tree(smooth, 0.01)
    move = 0.5 * (move + move[mirror] * (-1, 1, 1))
    halvings = 0
    for _ in range(DETAIL_ROUNDS):
        bad = crossing_vertices(smooth + move, tris, piece)
        if not len(bad):
            break
        wide = np.zeros(len(smooth), bool)
        wide[bad] = True
        for _g in range(2):
            wide |= np.array([wide[x].any() for x in nb])
        wide |= wide[mirror]
        move[wide] *= 0.5
        halvings += 1
    left = len(crossing_vertices(smooth + move, tris, piece))
    shape = bpy.data.meshes.new("k9_r1_detail")
    shape.from_pydata([tuple(p) for p in smooth + move], [], polys)
    tmp = bpy.data.objects.new("k9_r1_detail", shape)
    bpy.context.scene.collection.objects.link(tmp)
    tmp.matrix_world = obj.matrix_world
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj, tmp], selected_editable_objects=[obj, tmp]):
        bpy.ops.object.multires_reshape(modifier="Multires")
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(shape)
    return {"crossingVerticesLeft": left, "halvings": halvings}


def gates(obj, quads, pieces, tg, n_mirror, height, ring_c, ring_n, budget):
    pts, tris, piece, normals = evaluated(obj)
    cage = coords(obj.data)
    report = {"quads": budget, "allQuads": bool(quads.shape[1] == 4)}
    skin = quads[np.isin(pieces, (0, 1))]
    report["skinOpenEdges"], report["skinInvertedEdges"] = rv.open_edges(skin), rv.inverted_edges(skin)
    for s, p in (("L", 2), ("R", 3)):
        e = quads[pieces == p]
        report[f"ear{s}OpenEdges"] = rv.open_edges(e)
    report["crossings"] = crossings(pts, tris, piece, {"skin": (0, 1), "earL": (2,), "earR": (3,)})
    report["symmetryMm"] = round(float(np.abs(cage[n_mirror] * (-1, 1, 1) - cage).max()), 5)
    ahead = (pts - ring_c) @ ring_n > 0
    head_pts = pts[ahead & (piece == 1)]
    sub_tree = BVHTree.FromPolygons([tuple(p) for p in pts], tris[np.isin(piece[tris], (0, 1)).all(1)].tolist())
    there = np.linalg.norm(nearest(tg["skin"], head_pts) - head_pts, axis=1)
    back = np.linalg.norm(nearest(sub_tree, tg["skinPoints"]) - tg["skinPoints"], axis=1)
    report["headMm"] = {"meanP95Max": stats(np.concatenate([there, back])), "dogToTarget": stats(there), "targetToDog": stats(back)}
    for s, p in (("L", 2), ("R", 3)):
        e = pts[piece == p]
        et = BVHTree.FromPolygons([tuple(x) for x in pts], tris[(piece[tris] == p).all(1)].tolist())
        there = np.linalg.norm(nearest(tg[s], e) - e, axis=1)
        back = np.linalg.norm(nearest(et, tg["earPoints"][s]) - tg["earPoints"][s], axis=1)
        report[f"ear{s}Mm"] = stats(np.concatenate([there, back]))
    # print thickness: a ray straight in from each ear skin point to its far side, 2nd percentile, at 80 mm
    scale = PRINT_HEIGHT / height
    ear_ids = np.nonzero(piece == 2)[0]
    et = BVHTree.FromPolygons([tuple(x) for x in pts], tris[(piece[tris] == 2).all(1)].tolist())
    lowest = pts[ear_ids][:, 2].min()
    tall = np.ptp(pts[ear_ids][:, 2])
    depth = {"root": [], "flap": []}
    for i in ear_ids:
        hit = et.ray_cast(Vector(pts[i] - normals[i] * 0.01), Vector(-normals[i]), height)
        if hit[0] is None:
            continue
        zone = (pts[i][2] - lowest) / tall
        if zone < 0.2:
            continue                                        # sunk in the crown: never printed on its own
        depth["root" if zone < EAR_ROOT_ZONE else "flap"].append(hit[3])
    report["thinnestAt80mm"] = {k: round(float(np.percentile(v, 2)) * scale, 2) if v else None for k, v in depth.items()}
    report["earRule"] = {"flapMin": EAR_FLAP_MIN, "rootMin": EAR_ROOT_MIN}
    return report


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--neck", type=int, default=396)
    ap.add_argument("--no-detail", action="store_true", help="leave the cage under a plain Subdivision (no Multires)")
    args = ap.parse_args(argv)
    body = bpy.data.objects[f"{args.name}_body"]
    target = bpy.data.objects[f"{args.name}_target"]
    for md in body.modifiers:
        if md.type == "ARMATURE":
            md.show_viewport = False
    if body.data.shape_keys:
        for kb in body.data.shape_keys.key_blocks[1:]:
            kb.value = 0.0
    pts0 = coords(body.data)
    edges = {(min(e.vertices[0], e.vertices[1]), max(e.vertices[0], e.vertices[1])) for e in body.data.edges}
    ring, ring_c, ring_n = neck_ring(pts0, edges, args.neck)
    ring_pts = pts0[ring]
    tg = head_target(target, ring_c, ring_n)
    eyeball = pts0[np.unique([v for p in body.data.polygons if body.data.attributes["k9_piece"].data[p.index].value == 5 for v in p.vertices])]
    eye_l = eyeball[eyeball[:, 0] > 0].mean(0)
    eye_l = nearest(tg["skin"], [eye_l])[0]
    body_pts, body_quads, ring_new = cut_body(body, ring)

    lo, hi = tg["skinPoints"].min(0), tg["skinPoints"].max(0)
    lo[0], hi[0] = -max(-lo[0], hi[0]), max(-lo[0], hi[0])             # symmetric about x = 0
    counts = (args.n, max(2, round(args.n * (hi[1] - lo[1]) / (hi[0] - lo[0]))), args.n)
    box_pts, hq, hmirror, rim, eye_rims, unit = box_layout(counts, lo, hi, ring_c, eye_l)
    seeds = seed(box_pts, unit, tg["skin"], tg["seed"], lo, hi)
    head_pts, rim = lay_head(seeds, box_pts, hq, hmirror, rim, ring_pts, tg["skin"])

    ears = {}
    for s, sign in (("L", 1), ("R", -1)):
        if s == "L":
            ep, eq, en, least = build_ear(tg["earPoints"]["L"], tg["earRoot"]["L"], tg["height"])
            if outward(ep, eq) < 0:
                eq = eq[:, ::-1]
            ears[s] = (ep, eq, en, least)
        else:
            ears[s] = (ears["L"][0] * (-1, 1, 1), ears["L"][1][:, ::-1])

    # one object: body, head (its rim welded onto the body's ring ids), ears
    nb = len(body_pts)
    head_index = np.full(len(head_pts), -1)
    head_index[rim] = ring_new
    free = np.setdiff1d(np.arange(len(head_pts)), rim)
    head_index[free] = nb + np.arange(len(free))
    pts = np.vstack([body_pts, head_pts[free]])
    quads = [body_quads, head_index[hq]]
    pieces = [np.zeros(len(body_quads), int), np.ones(len(hq), int)]
    ear_ids = {}
    for s, p in (("L", 2), ("R", 3)):
        ear_ids[s] = len(pts) + np.arange(len(ears[s][0]))
        quads.append(ears[s][1] + len(pts))
        pieces.append(np.full(len(ears[s][1]), p))
        pts = np.vstack([pts, ears[s][0]])
    quads, pieces = np.vstack(quads), np.concatenate(pieces)
    mirror_all = mirror_by_tree(pts)
    obj = make_object(f"{args.name}_r1", pts, quads, pieces, body)

    n_l, least = ears["L"][2], ears["L"][3]
    least_rows = {"L": (ear_ids["L"], n_l, least), "R": (ear_ids["R"], n_l * (-1, 1, 1), least)}
    head_ids = nb + np.arange(len(free))
    fit_limit(obj, head_ids, ear_ids, mirror_all, tg["skin"], tg["skinPoints"][::3], {"L": tg["L"], "R": tg["R"]}, least_rows)

    untangled = untangle(obj, head_ids, mirror_all, rv.neighbours(quads, len(pts)))
    budget = {"head": int(len(hq)), "earL": int(len(ears["L"][1])), "earR": int(len(ears["R"][1])), "body": int(len(body_quads)),
              "eyeRimVertices": [int(len(r)) for r in eye_rims], "neckRing": NECK_N, "cells": list(counts)}
    report = {"k9": "retopo-head", "breed": args.name, "neck": args.neck, "earThinMm": tg["earThinMm"]}
    report.update(gates(obj, quads, pieces, tg, mirror_all, tg["height"], ring_c, ring_n, budget))
    report["untangleRounds"] = untangled
    if not args.no_detail:
        report["detail"] = add_detail(obj, tg, ring_c, ring_n)
        d = gates(obj, quads, pieces, tg, mirror_all, tg["height"], ring_c, ring_n, budget)
        report["detail"].update({k: d[k] for k in ("crossings", "headMm", "earLMm", "thinnestAt80mm")})
    # the inner eye rims and the neck rim, in the r1 object's ids, for R2
    obj["k9_r1_eye_rims"] = json.dumps([head_index[r].tolist() for r in eye_rims])
    obj["k9_r1_neck_ring"] = json.dumps(ring_new.tolist())
    body.hide_render = True                                 # not hide_viewport: photo_sheet reads its evaluated mesh
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out, compress=True)
    print(json.dumps(report))


def mirror_by_tree(pts, tol=1e-3):
    """Index of each point's X mirror (KD tree); every point must have one within tol mm."""
    from mathutils import kdtree
    kd = kdtree.KDTree(len(pts))
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()
    out = np.empty(len(pts), int)
    for i, p in enumerate(pts):
        co, j, d = kd.find((-p[0], p[1], p[2]))
        if d > tol:
            raise SystemExit(f"mirror: vertex {i} at {p.round(3)} has no mirror (nearest {d:.4f} mm)")
        out[i] = j
    return out


if __name__ == "__main__":
    main()

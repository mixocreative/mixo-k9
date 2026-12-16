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
  5. build_ear (D-EAR-3): each ear its own closed piece sunk into the crown (the plan allows ears overlapping the
     head): a cupped bat ear whose outline is the front photo's (photo_ear, bat_ear_grid: slanted root line, arched
     top), laid in the front view on the target ear's tip and crotch; its bowl the target's surface straight
     behind, its back along the sheet normal at the 80 mm print rule; the right ear is the left's mirror. Built
     twice: on the target's skin, then on the skull under the first ear (ear_cover + head_target's membrane),
     which is also what the head is fitted to near the ears (no temple stumps); the face keeps the fit on the
     target as it is (near_weight blend), so it does not move when the ears change.
  6. gates: self-crossings (subdivided; ears against the head are the allowed overlap), watertight after the weld,
     symmetry, distance to the target (head skin; the shown ear against the target's thin ear, both ways), ear
     thickness in model mm and at an 80 mm print (shown ear only: root up to EAR_ROOT_ZONE of its height, flap
     above, outside a rim band; the model's own rule since D-EAR-4 was reversed: ear_sheet), quad counts.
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
sys.path.insert(0, HERE)
import ear_shape as es  # noqa: E402  (pure numpy: the photo's ear outline)
import photo_fit as pf  # noqa: E402  (pure numpy: the photos' masks and landmarks)
import retopo_drop_ear as drop  # noqa: E402  (a hanging ear found from the side, D-EAR-5)
import socket_ear as so  # noqa: E402  (pure numpy: the head's ear socket and the catalogue ear on it, D-HEAD-EARS)

# The ear each breed has (photo folder id): "bat" upright, built from the front photo's outline on the target
# (D-EAR-3/4, build_ear); "drop" hanging, found on the target from the side (D-EAR-5, retopo_drop_ear); "socket"
# (D-HEAD-EARS): NO ear is built, the head carries the base's ear sockets and wears the catalogue ear (socket_ear.py).
# A breed not listed is refused: the ear builders need different things from the target and the photos.
EAR_TYPE = {"french-bulldog": "bat", "labrador": "drop", "beagle": "socket", "boxer": "socket",
            "border-collie": "socket",
            "chihuahua": "socket", "cocker-spaniel": "socket", "corgi": "socket", "dachshund": "socket", "german-shepherd": "socket", "golden-retriever": "socket", "pomeranian": "socket", "pug": "socket", "shih-tzu": "socket", "toy-poodle": "socket", "bernese": "socket", "great-dane": "socket", "miniature-schnauzer": "socket", "shiba-inu": "socket", "yorkshire-terrier": "socket", "greyhound": "socket", "maltese": "socket"}   # D-HEAD-BREEDS: boxer, collie wear a catalogue ear on the base socket (D-HEAD-EARS)
HEAD_PIECES = (2, 4, 5, 6, 7)      # k9_piece of make_dog_v2's body: head, face, eyeballs, tongue, ear parts
NECK_N = 24                        # the v2 tube's ring count (cage_v2.N): the hole's rim must match it
HOLE = 6                           # the neck hole: HOLE x HOLE quads, rim 4 * HOLE = NECK_N
BUNCH = (1.35, 1.0, 1.25)          # box_grid spacing power per axis: x and z packed to the face's middle
EYE_PATCH = (3, 2)                 # quads across x up of an eye's patch on the box's front face: a 10-vertex rim
EYE_SEED_REACH = 40.0              # seed: mm from the eye over which the front face's cells are laid as seen along its gaze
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
DETAIL_EAR = (8.0, 25.0)           # add_detail: mm from an ear's designed points: none nearer, full past the second
TANGENT_RELAX = 0.2                # fit_limit: share of the along-surface Laplacian per round (keeps quads even)
FIT_STEP = 0.9
LEVELS = 2
PRINT_HEIGHT = 80.0                # mm: the print the ear rule is held at (make_dog.PRINT_HEIGHT)
EAR_FLAP_MIN, EAR_ROOT_MIN = 2.5, 4.0   # mm at 80 mm (make_dog.EAR_FLAP_MIN / EAR_ROOT_MIN, D-EAR-1)
EAR_ROWS, EAR_COLS = 7, 5          # an ear piece: 7 rings of 10, both ends pinched shut: 68 quads (5 across: 4 bent the bowl flat)
EAR_PROFILE = np.linspace(0.0, 1.0, 11)   # photo_ear: heights (shares of root-line-middle -> tip) the outline is read at
EAR_SINK = 8.0                     # mm the ear's bottom ring lies inside the head, below its root ring
EAR_TOP = 0.97                     # the top ring's middle, share of the length (the pinched end rounds the tip just past it)
EAR_TIP = 0.2                      # photo_ear: share of the outline's width read at the tip that is kept there
EAR_CUP = (0.6, 0.5, 0.5)          # build_ear: the conch's depth (share of the half width) and where it is full (share of height, from - to)
EAR_MARGIN = 1.3                   # ear_sheet: thickness over the print rule (D-EAR-3): subdividing a flat tube thins its middle
HANG_SMOOTH = 4                    # ear_sheet, drop ear: rounds of smoothing of the deep back (0 crossings at 4; 12 crossed again)
EAR_FUSE = 6.0                     # ear_sheet, drop ear: mm the back of a part fused to the head lies inside the skin
EAR_TOP_THICK = 0.85               # ear_sheet: the closed top ring's share of the rule's thickness (a full one squared the tip)
EAR_RIM_BAND = 2.0                 # gates: mm at the print size from an ear's rim (side seams, top) or from the head's skin left out of the thinnest wall
EAR_ARCH = 0.15                    # the top ring's ends this share lower than its middle: a rounded tip
EAR_ROOT_IN = 2.0                  # build_ear: mm inside the skull's outline the outer root is kept (front view)
EAR_PASSES = 2                     # build_ear rounds: on the target's skin, then on the skull under the first ear
EAR_BLEND = (15.0, 35.0)           # mm from an ear: closer, the head is the skull fit's; further, the face fit's
EAR_CLEAR = 4.0                    # ear_cover: mm off an ear piece within which the target is the ear's, not the head's
EAR_SMOOTH = 2                     # build_ear: rounds of neighbour smoothing of the sheet normals the back is laid along
EAR_FIT = 0.8                      # fit_limit: share of an ear vertex's miss (designed - subdivided) moved per round
EAR_THIN = 1.8                     # thin_ears: skin thinner than this x the tagged ear's median thickness is ear
NECK_RELAX = (40.0, 8)             # mm ahead of the ring relaxed, rounds (a two-run head's seam crease)
NECK_EASE = 150.0                  # mm behind the neck ring over which a two-run body's neck is brought to the head's
NECK_PROBE = 3.0                   # mm ahead of the ring the head's neck is read at (rv.neck_ease's gap)
EAR_ROOT_ZONE = 0.45               # share of the ear's height above its root line that is root (EAR_SHEET's first, the gate's root)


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


def head_target(target, c, n, covered=None, ears=None, laid=None, dropped=None):
    """BVH trees of the target's head skin (ahead of the neck plane, no ear) and of each ear, and their points.
    With `covered` (ear_cover: target vertices under the ear pieces) the skin goes on under the ears as a smooth
    skull instead: the ears and the covered vertices are laid as a membrane on the rest (harmonic_fill).
    Why not just leave them out: the head cage over the hole was pulled to its rim and stood up as a fin.
    `ears` ({side: vertex mask}, a drop ear's from retopo_drop_ear.find) replaces thin_ears' growth from tags;
    `laid` (the target's points with its ears already laid on the skull: retopo_drop_ear.find) replaces the
    membrane; `dropped` (a vertex mask) takes the triangles at those vertices out of the skin (socket_target). Why not the membrane for a drop ear: its free flap is held only along its fused top, so the
    membrane closed it into a sheet hanging where the flap was, and the head fitted onto it stood out round the
    throat as a curtain (Labrador, 360 points 6+ mm out at the ear tips' height)."""
    me = target.data
    tp = coords(me)
    tris = triangles(me)
    ahead = (tp - c) @ n > 0
    if ears is None:
        ear, junction, limit = thin_ears(target, tp, {s: group_mask(target, f"region.ear-own.{s}") for s in "LR"}, ahead)
    else:
        ear, junction, limit = ears, np.zeros(len(tp), bool), None
    any_ear = ear["L"] | ear["R"]
    skin = tris[ahead[tris].all(1) & ~any_ear[tris].any(1)]
    sp = tp
    if covered is not None:
        edges = np.empty(len(me.edges) * 2, int)
        me.edges.foreach_get("vertices", edges)
        sp = rv.harmonic_fill(tp, edges.reshape(-1, 2), any_ear | covered)
        skin = tris[ahead[tris].all(1)]
    if laid is not None:
        sp, skin = laid, tris[ahead[tris].all(1) & (True if dropped is None else ~dropped[tris].any(1))]
    out = {"skin": BVHTree.FromPolygons([tuple(p) for p in sp], skin.tolist()), "earThinMm": None if limit is None else round(limit, 2),
           "skinPoints": sp[np.unique(skin)], "earPoints": {s: tp[ear[s]] for s in "LR"},
           "earRoot": {s: tp[junction & (np.sign(tp[:, 0]) == (1 if s == "L" else -1))] for s in "LR"}}
    for s in "LR":
        out[s] = BVHTree.FromPolygons([tuple(p) for p in tp], tris[ear[s][tris].all(1)].tolist())
    out["mesh"] = (sp, skin)                                  # the skin's points and triangles (to draw it)
    out["seed"] = BVHTree.FromPolygons([tuple(p) for p in tp], tris[ahead[tris].all(1)].tolist())
    out["height"] = float(tp[:, 2].max())
    return out


def socket_target(target, ring_c, ring_n, y_cut):
    """The skins a socket breed's head is fitted to (D-HEAD-EARS), as (fit, plain, ear faces' vertices): `plain` the target
    less its ears (retopo_drop_ear.find's mask, kept to y > y_cut: the flews hang free too, and the mask took the
    lips of the muzzle with the ear), `fit` the same with the fused part of each ear laid as a membrane over the skull under it
    (retopo_v2.harmonic_fill) and the free flap's triangles left out (the cheek under a free flap is the target's own skin; a
    membrane over it hung as a sheet below the jaw, and the head was fitted to that). Seeds are cast on `fit` too: a ray from
    the side onto the target would land on a flap's outer face.
    Trap: retopo_drop_ear.find's own `laid` puts an ear vertex at the skull map's x, which is 0 in the cells the side map calls
    invalid (the flap's ragged edge): a comb of sheets across the throat (Beagle's jaw shards). Not used here."""
    tp = coords(target.data)
    base = head_target(target, ring_c, ring_n, ears={s: np.zeros(len(tp), bool) for s in "LR"})
    found, ear_v, face_v, _laid = drop.find(tp, base["seed"], ring_c, ring_n)
    ear = {s: ear_v[s] & (tp[:, 1] > y_cut) for s in "LR"}
    free = np.zeros(len(tp), bool)
    for s in "LR":
        m = found[s]
        cells = m["free"].copy()
        for _ in range(SOCKET_FREE_GROW):                       # the cells round the free flap: its rim and where it rises off the cheek
            cells = cells | np.roll(cells, 1, 0) | np.roll(cells, -1, 0) | np.roll(cells, 1, 1) | np.roll(cells, -1, 1)
        i = np.clip(np.round((tp[:, 2] - m["zs"][0]) / drop.STEP).astype(int), 0, len(m["zs"]) - 1)
        j = np.clip(np.round((tp[:, 1] - m["ys"][0]) / drop.STEP).astype(int), 0, len(m["ys"]) - 1)
        free |= ear[s] & cells[i, j]
    edges = np.empty(len(target.data.edges) * 2, int)
    target.data.edges.foreach_get("vertices", edges)
    laid = rv.harmonic_fill(tp, edges.reshape(-1, 2), ear["L"] | ear["R"])
    plain = head_target(target, ring_c, ring_n, ears=ear)
    fit = head_target(target, ring_c, ring_n, ears=ear, laid=laid, dropped=free)
    fit["seed"] = fit["skin"]
    for t_ in (plain, fit):
        t_["earPoints"] = {s: tp[face_v[s] & (tp[:, 1] > y_cut)] for s in "LR"}
    return fit, plain


def eye_on_skin(skin, eye, toward_cam):
    """(point, normal) where the photo's triangulated eye landmark lies on the target's skin: found along the head-front
    camera's own view ray (`toward_cam`, unit, from the dog to the camera), so the eye keeps the place it has in that photo.
    Straight along +Y put the Labrador's eye 8 mm too high: the camera looks down 33 deg and the skin lies 27 mm behind the
    triangulated point. Shared by R1 (where the eye patch goes) and R2 (retopo_face.eye_frame: the lids), so they agree."""
    start = np.array(eye) + 60.0 * np.array(toward_cam)
    hit = skin.ray_cast(Vector(start), Vector(-np.array(toward_cam)), 200.0)
    if hit[0] is None:
        raise SystemExit("eye_on_skin: the eye's view ray misses the skin")
    return np.array(hit[0]), np.array(hit[1])


def photo_eye(skin, breed_id, cams_path):
    """(point, normal) of the photo's left eye on the skin (eye_on_skin), triangulated through the cameras photo_sheet.py solved on this dog
    (`cams_path`, its <prefix>.json); the same eye R2 cuts (retopo_face.photo_marks)."""
    views = pf.load_views(breed_id)
    got = json.load(open(cams_path))["views"]
    seen = {v: {"cam": (np.array(c["cam"][0]), c["cam"][1], np.array(c["cam"][2]))} for v, c in got.items() if v in views and "cam" in c}
    marks = pf.triangulate({v: views[v] for v in seen}, seen, ["eye.L"])
    return eye_on_skin(skin, marks["eye.L"], np.array(seen["head-front"]["cam"][0][2]))


def box_layout(counts, lo, hi, ring_c, eye, ear_at=None, eye_side=False, ear_shift=0):
    """Box topology for the head over its bounding box lo..hi: (seed points (V,3) on the box, quads, mirror,
    hole rim (ordered ids), eye inner rims, face of each vertex, ear sockets). The neck hole is HOLE x HOLE quads
    on the back face (+Y) at the ring's height; each eye a patch on the front face (-Y) at its x, z, inset twice.
    `ear_at` (y, z mm: the front-top corner of the left ear's root; D-HEAD-EARS) also cuts a 2 x 4 cell hole in each
    side face (x +, and its mirror) whose 12-vertex rim is the ear socket ring, in D-SOCKET-1 slot order
    (socket_ear.order_ring; the right ring is the left's mirror vertex for vertex): {"ear.L": ids, "ear.R": ids,
    "cells": (i0, j0)} in the returned point numbering; None without `ear_at`. `ear_shift`: cells the ear patch is moved back along y
    (negative: forward) from the root landmark's box line (D-EAR-SHIFT)."""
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
    if eye_side:
        # `eye_side`: the eye looks more out than forward (a beagle's), so its patch goes on the side face (0, +X: (u, v) = (y, z)),
        # where the cells' rays run along the eye's own gaze; on the front face they pile onto the muzzle's side wall into
        # slivers and the lid rings fold them (509 crossings; D-HEAD-EARS)
        ci, cj = (np.interp(e[k], lines(k), np.arange(counts[k] + 1)) for k in (1, 2))
        i0 = int(np.clip(round(ci - w / 2), 1, ny - w - 1))
        j0e = int(np.clip(round(cj - h / 2), 1, nz - h - 1))
        left = rv.block(cells, 0, i0, j0e, w, h)
    else:
        ci, cj = (np.interp(e[k], lines(k), np.arange(counts[k] + 1)) for k in (0, 2))   # the eye's place in front-face cells
        i0 = int(np.clip(round(ci - w / 2), nx // 2, nx - w))               # the left eye's patch stays off the midline
        j0e = int(np.clip(round(cj - h / 2), 0, nz - h))
        left = rv.block(cells, 3, i0, j0e, w, h)                           # face 3 is -Y: (u, v) = (x, z)
    right = rv.mirror_quads(q, left, mirror)
    ears, drop_ears = None, np.zeros(0, int)
    if ear_at is not None:
        # face 0 is +X: (u, v) = (y, z). The patch's front-top corner takes the box line nearest the root; one cell in
        # from the face's edges so the ring never lies on the crown's or the cheek's box edge
        wp, hp = so.PATCH
        ys = lo[1] + (lines(1) + 1) / 2 * (hi[1] - lo[1])
        zs = lo[2] + (lines(2) + 1) / 2 * (hi[2] - lo[2])
        i0s = int(np.clip(np.argmin(np.abs(ys - ear_at[0])) + ear_shift, 1, ny - wp - 1))
        j0s = int(np.clip(np.argmin(np.abs(zs - ear_at[1])) - hp, 1, nz - hp - 1))
        ear_l = rv.block(cells, 0, i0s, j0s, wp, hp)
        if np.intersect1d(ear_l, left).size:
            # an eye_side eye patch is on this face too: dropping the ear cells would cut its inset rings open
            # (Chihuahua shift 1: 24 open edges round the eyes, the socket ring welded at the eye; D-EAR-EYE)
            raise ValueError(f"box_layout: the ear patch at cell {i0s},{j0s} overlaps the eye patch")
        ear_r = rv.mirror_quads(q, ear_l, mirror)
        loop = rv.rim_loop(q, ear_l)
        world = lo + (p + 1) / 2 * (hi - lo)
        ears = {"loop": so.order_ring(loop, world), "cells": (i0s, j0s)}
        drop_ears = np.concatenate([ear_l, ear_r])
    rims = []
    for region in (left, right):
        for share in EYE_INSETS:
            p, q, inner = rv.inset(p, q, region, share)
        rims.append(inner)
    rim = rv.rim_loop(q, hole)[::-1]                                    # walked from outside the hole: the head's side
    p, q, new = rv.cut(p, q, np.concatenate([hole, drop_ears]))
    mirror = rv.mirror_map(p)
    if ears is not None:
        left_ring = new[ears["loop"]]
        ears = {"ear.L": left_ring, "ear.R": mirror[left_ring], "cells": ears["cells"]}
    return lo + (p + 1) / 2 * (hi - lo), q, mirror, new[rim], [new[r] for r in rims], p, ears


def nearest(tree, pts):
    return np.array([tree.find_nearest(Vector(p))[0] for p in pts])


def eye_view(eye, p):
    """(origin, ray direction) of the box front vertex `p` cast along the eye's gaze: p's offset from the eye seen across
    the gaze (an orthographic view along the skin's normal at the eye, `eye` = (point, outward normal)), blended back
    to the box's straight-in ray over EYE_SEED_REACH mm. (None, None) beyond it."""
    point, normal = eye
    d = np.linalg.norm(p - point)
    t = 1.0 - d / EYE_SEED_REACH
    if t <= 0:
        return None, None
    t = t * t * (3 - 2 * t)
    a = np.array((1.0, 0.0, 0.0)) - normal * normal[0]
    a /= np.linalg.norm(a)
    b = np.cross(normal, a)
    b = b if b[2] > 0 else -b
    flat = point + a * ((p - point) @ a) + b * ((p - point) @ b)
    return p + t * (flat - p), (1 - t) * np.array((0.0, 1.0, 0.0)) - t * normal


def seed(box_pts, unit, tree, seed_tree, lo, hi, eye=None):
    """Each box vertex cast straight in along its box face's normal from outside the box (the front face an
    orthographic front view of the face); a vertex on an edge, on the back face or whose ray misses takes the
    nearest point. `seed_tree` holds the ears too: a ray down through an ear's root would else fall through the
    hole and land on the throat's inside. `eye` ((point, normal) of the left eye on the skin) lays the front face's cells
    near each eye as seen along its gaze (eye_view): cast straight in, an eye on the steep side of a beagle's skull came
    out as a 3 x 6 mm rim for a 10 mm ball (D-HEAD-EARS)."""
    out = nearest(tree, box_pts)
    reach = float(np.max(hi - lo))
    for k, (p, u) in enumerate(zip(box_pts, unit)):
        on = np.isclose(np.abs(u), 1.0)
        if on.sum() != 1 or (on[1] and u[1] > 0):
            continue
        ax = int(np.nonzero(on)[0][0])
        d = np.zeros(3)
        d[ax] = -np.sign(u[ax])
        origin = p - d * reach
        if eye is not None and on[1]:
            mine = eye if p[0] > 0 else (eye[0] * (-1, 1, 1), eye[1] * (-1, 1, 1))
            near, aim = eye_view(mine, p)
            if near is not None:
                origin, d = near - aim * reach, aim / np.linalg.norm(aim)
        hit = seed_tree.ray_cast(Vector(origin), Vector(d))
        # a hit from inside (the face looks along the ray) keeps the nearest point. Trap: the target is open at
        # the neck plane, and on a long, tilted neck (Labrador, ring 372) the box's bottom face cast up through
        # the opening onto the INSIDE of the crown: a sheet folded through the head, its edge a ledge round the
        # throat
        if hit[0] is not None and hit[1].dot(Vector(d)) < 0:
            out[k] = hit[0]
    return out


def centre_rims(seeds, rims, eye, skin):
    """`seeds` with each eye's rim carried (whole, then back onto the skin) so its middle lies on the photo's eye `eye`
    (left, then its mirror for the right). Why: the rim sits on a box cell line, up to half a cell (30 mm on a beagle's
    head) from the eye, and the lid rings, placed at the eye, then dragged the cells between them 16 mm across."""
    out = seeds.copy()
    for rim, target in zip(rims, (eye, eye * (-1, 1, 1))):
        out[rim] = nearest(skin, out[rim] + (target - out[rim].mean(0)))
    return out


def lay_head(seeds, box_pts, quads, mirror, rim, ring_pts, tree, hold=()):
    """Head cage points on the target: the seeds, then relax-and-project rounds with the rim on the body ring.
    The rim pairs with the ring by their x, z seen from behind (the back face's rim against the ring)."""
    pts = seeds.copy()
    order = rv.pair_rim(box_pts[rim] * (1, 0, 1), ring_pts * (1, 0, 1))
    rim = rim[order]
    nb = rv.neighbours(quads, len(pts))
    free = np.ones(len(pts), bool)
    free[rim] = False
    free[list(hold)] = False                                            # `hold`: seeded, not relaxed (the eye rims)
    for _ in range(RELAX_ROUNDS):
        pts[rim] = ring_pts
        mean = np.array([pts[list(s)].mean(0) for s in nb])
        pts[free] += RELAX * (mean[free] - pts[free])
        pts[free] = nearest(tree, pts[free])
        pts = rv.symmetrize(pts, mirror)
    pts[rim] = ring_pts
    return pts, rim


def photo_ear(breed_id):
    """The ear's outline from the front photos (D-EAR-2: the front is the major ear reference), in shares of its
    root-line-middle -> tip length (ear_shape.ear_profile, front and head-front, both ears averaged): (centres,
    halves at EAR_PROFILE, crotch (across, up), outer root (across, up), lean: the ear axis's outward turn from
    upright, radians). None without photos or ear landmarks."""
    if not os.path.exists(os.path.join(pf.PHOTOS, breed_id, "masks.npz")):
        return None
    views, found = pf.load_views(breed_id), []
    for view in ("front", "head-front"):
        v = views.get(view)
        for side, out in (("L", 1.0), ("R", -1.0)):
            names = [f"ear_tip.{side}", f"ear_root_front.{side}", f"ear_root_outer.{side}"]
            if v is None or not all(n in v["marks"] for n in names):
                continue
            base, axis, across, length, centres, halves = es.ear_profile(v["mask"], *(v["marks"][n] for n in names), EAR_PROFILE)
            share = lambda p: np.array([(p - base) @ across, (p - base) @ axis]) / length
            lean = np.arctan2(out * axis[0], -axis[1])      # the photo's rows run down: up is -y
            found.append((centres / length, halves / length, share(v["marks"][names[1]]), share(v["marks"][names[2]]), lean))
    if not found:
        return None
    centres, halves, root_in, root_out, lean = (np.mean([f[k] for f in found], 0) for k in range(5))
    # never narrower toward the root than above it: the photo's lowest bands are cut by the slanted root line
    # (they read half the ear), and a bat ear is widest at its root (make_dog_v2.ear_outline's same trap)
    # and the tip narrows: the band read at height 1 reaches below it (0.15 of the length wide), and the top
    # ring drawn that wide subdivided to a square-topped paddle; drawn as a point (0) the closed top, deeper
    # than wide, creased into a notch
    halves = np.maximum.accumulate(halves[::-1])[::-1]
    halves[-1] *= EAR_TIP
    return centres, halves, root_in, root_out, float(lean)


def photo_ear_root(breed_id, skin_points, eye):
    """Where the photo puts a hanging ear (D-HEAD-EARS), in the model's side plane, mm: the side photo's nose and eye
    landmarks fix a 2-D similarity to the target's nose (its front-most point on the middle) and eye
    (socket_ear.photo_similarity); the ear's root-front, root-back and tip landmarks go through it.
    Returns {"at": (y, z) of the root's front-top corner, "back": (y, z), "tip": (y, z), "length": mm from the root's
    top to the tip: the drop (down z) for a hanging ear; for one that stands or sticks out (tip no further down than across) the straight root-to-tip distance, "scaleMmPx", "turnDeg"}. Raises without the side photo's landmarks."""
    view = pf.load_views(breed_id).get("side")
    names = ("nose", "eye.L", "ear_root_front.L", "ear_root_back.L", "ear_tip.L")
    if view is None or not all(n in view["marks"] for n in names):
        raise SystemExit(f"retopo_head: {breed_id} needs the side photo's {names} landmarks to place its ears")
    mid = skin_points[np.abs(skin_points[:, 0]) < 5.0]
    nose = mid[np.argmin(mid[:, 1])]
    to_model, scale, turn = so.photo_similarity(view["marks"]["nose"], view["marks"]["eye.L"], nose[[1, 2]], eye[[1, 2]])
    front, back, tip = (to_model(view["marks"][n]) for n in names[2:])
    return {"at": (float(front[0]), float(front[1])), "back": back.tolist(), "tip": tip.tolist(), "length": float(front[1] - tip[1]) if front[1] - tip[1] > abs(front[0] - tip[0]) else float(np.hypot(*(front - tip))),
            "scaleMmPx": round(scale, 4), "turnDeg": round(turn, 2)}


def ear_depth(tree, x, z, y0, reach, front_max):
    """The target's front-most surface at front-view (x, z): a ray from y0 straight back (+Y). Returns its point,
    or None where the ray misses, starts inside (the first face met faces away) or first meets skin behind
    `front_max` (the skull behind the ear)."""
    hit = tree.ray_cast(Vector((x, y0, z)), Vector((0.0, 1.0, 0.0)), reach)
    if hit[0] is None or hit[1].y > 0 or hit[0].y > front_max:
        return None
    return np.array(hit[0])


def build_ear(cloud, tree, skin, height, outline):
    """The left ear piece (points, quads, designed points) as a cupped bat ear whose wall holds the print rule (D-EAR-3, D-EAR-4). Its outline
    is the front photo's (`outline`, photo_ear: bat_ear_grid from the root line to an arched top), turned by the
    photo's lean and laid in the front view sized and placed on the target ear's tip and crotch, its outer root
    kept inside the skull's outline. Its front (the bowl) is the target's surface straight behind each grid
    point (ear_depth), deepened into the photo's conch (rv.ear_cup); its back lies the print rule's wall behind
    along the sheet's inward normal (ear_sheet), part of it inside the skull where the ear lies on it. A ring below the
    root ring is sunk EAR_SINK into the head along one inward normal (closed inside).
    The designed points are what the SUBDIVIDED ear must pass through (fit_limit moves the cage to them)."""
    centres, halves, root_in, root_out, lean = outline
    tip = cloud[np.argmax(cloud[:, 2])]
    inner = cloud[cloud[:, 0] < cloud[:, 0].min() + 2.0]
    crotch = inner[np.argmin(inner[:, 2])]               # the inner edge's foot: where the ear leaves the crown
    upright = lambda p: rv.turn_2d(p, -lean)              # share space -> the photo's upright frame (outward = +x)
    scale, shift = rv.fit_scale_shift(upright(np.array([root_in, (0.0, 1.0)])), np.array([crotch[[0, 2]], tip[[0, 2]]]))
    grid, above = rv.bat_ear_grid(EAR_ROWS - 1, EAR_COLS, EAR_PROFILE, centres, halves, root_in, root_out, EAR_TOP, EAR_ARCH)
    xz = scale * upright(grid) + shift
    # The outer root on the head's side: the photo's outer root lies on the head's outline, but placed by the
    # target's tip and crotch it can land outside the target's narrower skull, and the ear's foot then stood off
    # the cheek as a lobe with a dark notch under it (the r1b seam). So the lower rows are pulled in across the
    # ear until the outer root lies EAR_ROOT_IN inside the skull's outline at its height, eased out by the top.
    ys = np.linspace(cloud[:, 1].min() - 20.0, cloud[:, 1].max() + 20.0, 15)
    side = max((h[0].x for y in ys if (h := skin.ray_cast(Vector((xz[0, -1, 0] + 60.0, y, xz[0, -1, 1])), Vector((-1.0, 0.0, 0.0)), 120.0))[0] is not None),
               default=None)
    if side is not None and xz[0, -1, 0] > side - EAR_ROOT_IN:
        pull = (side - EAR_ROOT_IN - xz[0, -1, 0]) * np.clip(1 - above / 0.6, 0, 1) * np.linspace(0, 1, EAR_COLS)
        xz[..., 0] += pull
    y0, reach = cloud[:, 1].min() - 12.0, np.ptp(cloud[:, 1]) + 60.0
    front, seen = np.zeros(above.shape + (3,)), np.zeros(above.shape, bool)
    for r, c in np.ndindex(above.shape):
        got = ear_depth(tree, xz[r, c, 0], xz[r, c, 1], y0, reach, cloud[:, 1].max())
        if got is not None and got[1] > cloud[:, 1].min() - 3.0:   # further forward: the brow, not the ear
            front[r, c], seen[r, c] = got, True
    # a grid point the target ear does not reach (the photo's outline is wider) takes its neighbours' depth
    full = np.ones(above.shape, bool)                     # filled first, so the fit never extrapolates
    front[..., 1] = rv.fit_grid(rv.fill_grid(front[..., 1], seen), full, 2, 2)
    front[..., 0], front[..., 2] = xz[..., 0], xz[..., 1]
    normal = rv.smooth_grid(rv.sheet_normals(front, (0.0, -1.0, 0.0)), EAR_SMOOTH)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    # the conch: the target's bowl is shallow (Hunyuan fills the ear), and a thin sheet laid on it read from 3/4
    # as a flat blade; the photo's ear is a deep cup opening forward, rims standing in front of its middle
    front[..., 1] += rv.ear_cup(above, np.linspace(-1.0, 1.0, EAR_COLS), np.linalg.norm(xz[:, -1] - xz[:, 0], axis=-1) / 2, EAR_CUP)
    return ear_sheet(front, above, normal, skin, height)


def ear_sheet(front, above, normal, skin, height, hanging=False):
    """An ear piece (points, quads, designed points) from its outer face `front` (rows, cols, 3: ring 0 on the
    root line), each point's share of the way from the root (`above`) and the face's outward unit normals: the
    back the print rule's wall behind along them (a hanging ear's: its outer face moves out, see below), and a ring sunk EAR_SINK
    into the head below the root ring. Shared by every ear type (build_ear: bat; retopo_drop_ear: drop).
    `hanging` (a drop ear, whose flap hangs DOWN from the root): the sunk ring goes in and away from the flap,
    and the back is never pulled under the skull (the flap hangs over the cheek; pulled in near its tip, the
    back edge twisted through the front: 12 crossings an ear). Trap: sunk straight in along the skull's normal at the crown (down and in), it landed under the root ring,
    on the flap's side, and the first two rings folded (96 crossings an ear)."""
    # D-EAR-4 (reversed 2026-12-15): the print rule is the model's, not the export's (export thickening failed).
    # The wall is the rule at the default print (EAR_ROOT_MIN / EAR_FLAP_MIN mm at PRINT_HEIGHT) in model mm by this
    # dog's own scale (height / PRINT_HEIGHT), x EAR_MARGIN, as thick as the rule even where the target's ear is thin.
    # Trap: it is 11-30 mm model, thicker than the target's ear. The BACK takes all of it, so the outer face (the bowl
    # and the ear's silhouette) keeps its shape: a bat ear's back lies behind the cup; a hanging ear's back (cheek
    # side) goes toward the cheek and is fused to the head where the skin is nearer.
    to_model = height / PRINT_HEIGHT
    least = rv.ear_least(above, EAR_MARGIN * EAR_ROOT_MIN * to_model, EAR_MARGIN * EAR_FLAP_MIN * to_model, EAR_ROOT_ZONE)
    least[-1] *= EAR_TOP_THICK
    if hanging:
        # D-EAR-4, drop ear: the outer face stays (the photo's flat leather); the wall grows toward the cheek, the hidden
        # side, and stops EAR_FUSE inside the skin where the skin is nearer than the rule's wall: there ear and head
        # print as one solid, the gap filled (the gate counts a wall that ends inside the head as solid). Only the part
        # hanging further off the cheek than the wall keeps its own back. Trap: growing the wall OUTWARD stood the ear
        # 43 mm off the head as a slab; the deep back along the lumpy outer face folded on itself (168 crossings): HANG_SMOOTH.
        for r, c in np.ndindex(above.shape):
            hit = skin.ray_cast(Vector(front[r, c]), Vector(-normal[r, c]), float(least[r, c]) + EAR_FUSE)
            if hit[0] is not None:
                least[r, c] = min(least[r, c], (Vector(front[r, c]) - hit[0]).length + EAR_FUSE)
        least = rv.smooth_grid(least, EAR_SMOOTH)          # an even back: neighbours that reach the skin and ones that do not folded it
        back = rv.smooth_grid(front - normal * least[..., None], HANG_SMOOTH)    # a deep back along a lumpy outer face folds: evened
    else:
        back = front - normal * least[..., None]
    # the sunk ring: the root ring carried EAR_SINK into the head along ONE inward normal (the skull's, averaged
    # over the ring): carried apart along their own normals, front and back crossed (67 pairs); one normal per
    # column, the thin sheet's sunk middle crossed its back (R1c, 13 pairs). Moving the root line itself into the
    # skull (to hide its foot) crossed too (10-22 pairs): the outer root is pulled inside the outline instead.
    inward = np.array([-np.array(skin.find_nearest(Vector(f))[1]) - np.array(skin.find_nearest(Vector(b))[1])
                       for f, b in zip(front[0], back[0])])
    inward = inward.mean(0) / np.linalg.norm(inward.mean(0))
    if hanging:
        away = (front[0] - front[1]).mean(0)
        inward = inward + away / np.linalg.norm(away)
    inward = EAR_SINK * inward / np.linalg.norm(inward)
    front, back = np.vstack([[front[0] + inward], front]), np.vstack([[back[0] + inward], back])
    designed = rv.ear_shell(front, back)
    return designed.copy(), rv.ear_grid(EAR_ROWS, EAR_COLS), designed


def build_drop_ear(found, tree, skin, height):
    """The left ear piece (points, quads, designed points) as a thin hanging ear (D-EAR-5): its outer face the
    target's, found from the side (retopo_drop_ear.front_grid), the rest as every ear's (ear_sheet). No conch:
    a drop ear's leather lies flat on the cheek."""
    front, above = drop.front_grid(found, tree, EAR_ROWS - 1, EAR_COLS, EAR_PROFILE)
    normal = rv.smooth_grid(rv.sheet_normals(front, (1.0, 0.0, 0.0)), EAR_SMOOTH)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    return ear_sheet(front, above, normal, skin, height, hanging=True)


def ear_cover(points, ears):
    """Target vertices under an ear piece: inside it or within EAR_CLEAR of its surface (ears: [(points, quads)]
    wound outward). Why: the target's ear runs on down the skull's side as a thick ridge (thin_ears stops where
    the skin is thick), and the head skin laid on that ridge stood out of each temple as a stump under the ear.
    Left out of the head's target, the skin there is bridged by the fit; the ear piece covers it."""
    out = np.zeros(len(points), bool)
    up = Vector((0.0, 0.0, 1.0))
    for pts, quads in ears:
        tree = BVHTree.FromPolygons([tuple(p) for p in pts], np.vstack([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]).tolist())
        lo, hi = pts.min(0) - EAR_CLEAR, pts.max(0) + EAR_CLEAR
        for i in np.nonzero(((points > lo) & (points < hi)).all(1))[0]:
            p = Vector(points[i])
            if tree.find_nearest(p)[3] < EAR_CLEAR:
                out[i] = True
                continue
            # inside: an odd number of crossings straight up (the nearest face's normal misjudged it, and the
            # brow and cheeks fell under the ear: 7,285 vertices)
            hits, o = 0, p
            while (h := tree.ray_cast(o, up))[0] is not None:
                hits, o = hits + 1, h[0] + up * 1e-3
            out[i] = hits % 2 == 1
    return out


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


def fit_limit(obj, head_ids, ear_ids, mirror_all, tree, skin_points, designed):
    """Rounds: every head cage vertex moves by its subdivided point's miss to the target's head skin, averaged
    with the pull of the target points it is nearest to that the surface misses (both ways: one way alone leaves
    the nose pad and the nose roll inside the cage's smooth surface); every ear cage vertex by EAR_FIT of its
    subdivided point's miss to its designed point (build_ear), so the SUBDIVIDED ear has the designed bowl, rim
    and thickness; then the whole is symmetrized. Returns the cage's points."""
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
        # The ears are NOT fitted to the target: drawn onto its thin ear, front and back met the same skin and the
        # piece folded (60-90 crossings, 0.04 mm at 80 mm). They go to their own designed points (below).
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
        for s, ids in ear_ids.items():
            pts[ids] += EAR_FIT * (designed[s] - sub[ids])
        pts = rv.symmetrize(pts, mirror_all)
        me.vertices.foreach_set("co", pts.ravel())
        me.update()
    return coords(me)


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
        # the head's own crossings only: the fitted body's (Labrador: 121 at the tail root, under Subdivision
        # without its Multires) are not the head's, and smoothing the head vertices nearest them pulled a spike
        # out of the crown
        bad = crossing_vertices(full, tris, piece)
        bad = bad[piece[bad] == 1]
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


def add_detail(obj, tg, ring_c, ring_n, keep_out=()):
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
    from mathutils import kdtree
    for points, near, far in keep_out:
        # none near `points` (each (points, near mm, far mm)): near an ear the skin target is the membrane laid
        # under it (head_target covered), whose edge against the crown came through as a jagged ridge; near
        # an opened eye or mouth (retopo_face) it is Hunyuan's closed lids and lips
        kd = kdtree.KDTree(len(points))
        for k, e in enumerate(points):
            kd.insert(e, k)
        kd.balance()
        d = np.array([kd.find(p)[2] for p in smooth])
        fade *= 1 - rv.near_weight(d, near, far)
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
    # the field is only evened left-right, so a breed whose subdivided cage is mirror-exact to 0.1 mm, not 0.01 (Beagle), still pairs
    mirror = mirror_by_tree(smooth, 1.0)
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


def ear_rim(ring_points, rows, cols, step=1.0):
    """Points (n, 3) along an ear piece's rim from its cage points (ear_grid's order: ring r = front 0..cols-1, then back
    cols-1..0): each side seam (column 0 and cols-1, front and back joined at their middle) from the root ring up, the
    top seam across and the root ring's edges, sampled every `step` mm. The rim is where front and back meet, so no wall reads there (EAR_RIM_BAND)."""
    ring = np.asarray(ring_points, float).reshape(rows, 2 * cols, 3)
    seam = lambda a, b: 0.5 * (ring[:, a] + ring[:, b])
    # plus the sunk ring's two edges (the root cap meets the faces there: on a drop ear, whose wall grows outward, that
    # cap stands outside the head as a wedge whose edge reads as a zero wall)
    lines = [seam(0, 2 * cols - 1), seam(cols - 1, cols), 0.5 * (ring[-1, :cols] + ring[-1, cols:][::-1]), ring[0, :cols], ring[0, cols:]]
    out = []
    for line in lines:
        for a, b in zip(line[:-1], line[1:]):
            out.append(a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / step)))[:, None])
    return np.concatenate(out)


def gates(obj, quads, pieces, tg, n_mirror, height, ring_c, ring_n, budget, root_top=False, socket=False):
    """`socket` (D-HEAD-EARS): the ears are catalogue parts welded to the head's rings, so the skin is watertight only
    with them (the head alone has the sockets' holes), an ear's own open edges are its 12-vertex root ring, an ear
    against the head is reported as `earVsHead`, and the ear is neither compared to the target nor held to a print
    thickness (the catalogue's own rule)."""
    pts, tris, piece, normals = evaluated(obj)
    cage = coords(obj.data)
    report = {"quads": budget, "allQuads": bool(quads.shape[1] == 4)}
    skin = quads[np.isin(pieces, (0, 1, 2, 3) if socket else (0, 1))]
    report["skinOpenEdges"], report["skinInvertedEdges"] = rv.open_edges(skin), rv.inverted_edges(skin)
    for s, p in (("L", 2), ("R", 3)):
        e = quads[pieces == p]
        report[f"ear{s}OpenEdges"] = rv.open_edges(e) - (so.RING if socket else 0)
    groups = {"skin": (0, 1), "head": (1,), "earL": (2,), "earR": (3,)}
    report["crossings"] = crossings(pts, tris, piece, {**groups, "headEars": (1, 2, 3)} if socket else groups)
    if socket:
        c = report["crossings"]
        c["earVsHead"] = c.pop("headEars") - c["head"] - c["earL"] - c["earR"]
    report["symmetryMm"] = round(float(np.abs(cage[n_mirror] * (-1, 1, 1) - cage).max()), 5)
    ahead = (pts - ring_c) @ ring_n > 0
    head_pts = pts[ahead & (piece == 1)]
    sub_tree = BVHTree.FromPolygons([tuple(p) for p in pts], tris[np.isin(piece[tris], (0, 1)).all(1)].tolist())
    there = np.linalg.norm(nearest(tg["skin"], head_pts) - head_pts, axis=1)
    back = np.linalg.norm(nearest(sub_tree, tg["skinPoints"]) - tg["skinPoints"], axis=1)
    report["headMm"] = {"meanP95Max": stats(np.concatenate([there, back])), "dogToTarget": stats(there), "targetToDog": stats(back)}
    if socket:
        return report
    # the ears are judged where they show: points outside the head's skin (the root sunk in the skull is
    # neither seen nor printed on its own); the target's thin ear both ways
    outside = np.array([(Vector(p) - h[0]).dot(h[1]) > 0 for p, h in ((p, sub_tree.find_nearest(Vector(p))) for p in pts)])
    for s, p in (("L", 2), ("R", 3)):
        e = pts[(piece == p) & outside]
        et = BVHTree.FromPolygons([tuple(x) for x in pts], tris[(piece[tris] == p).all(1)].tolist())
        there = np.linalg.norm(nearest(tg[s], e) - e, axis=1)
        back = np.linalg.norm(nearest(et, tg["earPoints"][s]) - tg["earPoints"][s], axis=1)
        report[f"ear{s}Mm"] = {"meanP95Max": stats(np.concatenate([there, back])), "dogToTarget": stats(there), "targetToDog": stats(back)}
    # print thickness: a ray straight in from each shown ear point to its far side, 2nd percentile, at 80 mm;
    # root up to EAR_ROOT_ZONE of the shown ear's height from its root (the bottom; a drop ear's: the top), flap past
    scale = PRINT_HEIGHT / height
    ear_ids = np.nonzero((piece == 2) & outside)[0]
    et = BVHTree.FromPolygons([tuple(x) for x in pts], tris[(piece[tris] == 2).all(1)].tolist())
    lowest, highest = pts[ear_ids][:, 2].min(), pts[ear_ids][:, 2].max()
    tall = highest - lowest
    depth = {"root": [], "flap": []}
    rim = ear_rim(pts[:len(cage)][np.nonzero(piece[:len(cage)] == 2)[0]], EAR_ROWS, EAR_COLS)
    in_band = lambda p: np.linalg.norm(rim - p, axis=1).min() < EAR_RIM_BAND / scale     # the rim is no wall
    for i in ear_ids:
        # also the band along the head's skin: where the ear leaves the skull its surface runs along the skin and a ray
        # along its normal reads that grazing path, not a wall
        if in_band(pts[i]) or sub_tree.find_nearest(Vector(pts[i]))[3] < EAR_RIM_BAND / scale:
            continue
        hit = et.ray_cast(Vector(pts[i] - normals[i] * 0.01), Vector(-normals[i]), height)
        # a wall is read only where the ray meets the far FACE (its outward normal along the ray, 60 deg at most): a ray out
        # through the rim, or along the root's cap, measures the rim, not the wall
        if hit[0] is not None:
            h = sub_tree.find_nearest(hit[0])
            if (hit[0] - h[0]).dot(h[1]) < 0:        # the wall ends inside the head: ear and head are one solid there (drop ears)
                continue
        if hit[0] is not None and np.dot(hit[1], -normals[i]) > 0.5 and not in_band(np.array(hit[0])):
            share = (highest - pts[i][2] if root_top else pts[i][2] - lowest) / tall
            depth["root" if share < EAR_ROOT_ZONE else "flap"].append(hit[3])
    report["thinnestModelMm"] = {k: round(float(np.percentile(v, 2)), 2) if v else None for k, v in depth.items()}
    report["thinnestAt80mm"] = {k: round(float(np.percentile(v, 2)) * scale, 2) if v else None for k, v in depth.items()}
    # D-EAR-4 (reversed 2026-12-15): the rule is the model's (ear_sheet); the rim band is left out of the reading
    report["earRule"] = {"flapMin": EAR_FLAP_MIN, "rootMin": EAR_ROOT_MIN, "appliedAt": "model", "rimBandMm": EAR_RIM_BAND}
    return report


SOCKET_LIPS = 45.0                 # socket_target: mm in front of the ear's root the target is never ear (the lips)
SOCKET_FREE_GROW = 3               # socket_target: cells (2 mm) the free flap's cells are grown by before its triangles are left out
SOCKET_CLEAR = 30.0                # main (socket): mm ahead of the neck plane the skin must lie to set the box's width
# seat_ears, in turn: (hug gap or None, mm the flap's path starts further off the skin, catalogue size); None = not laid on the skin.
# The first five are the original tries (a breed that seats clean on one keeps exactly that ear); the rest lay the hanging flap on the
# skin (D-EAR-SHIFT: a Toy Poodle's pendant hangs on a cheek wider than its ring: 272 crossings at any stand-off, 0 hugged 6 mm off, started 20 out).
SEAT_TRIES = ((None, 0.0), (None, 4.0), (None, 8.0), (None, 14.0), (None, 20.0), (3.0, 0.0), (6.0, 0.0), (10.0, 0.0), (3.0, 14.0),
              (6.0, 14.0), (8.0, 14.0), (10.0, 14.0), (6.0, 20.0), (8.0, 20.0), (10.0, 20.0), (6.0, 8.0))


def seat_ears(obj, body, quads, pieces, mirror, rings, root, part_id):
    """The catalogue ear (socket_ear.seat_ear) on each of the fitted head's socket rings, welded to them (the part's root
    ring IS the head's ring, as the app copies it, D-PARTS-3); the object made again with the ears as pieces 2 / 3.
    Input: the earless object, its cage quads / pieces / mirror, the rings (ids of obj, slot order) of each side, photo_ear_root's
    answer, the part. The flap's path starts off the skin by the first of SEAT_TRIES at which nothing crosses (an ear against itself or the head; the head's and body's own crossings are not counted).
    Output: (object, quads, pieces, cage points, mirror, the ears' cage points, report). The earless object is removed."""
    import parts_v2 as pv
    cage = coords(obj.data)
    sub, _t, sub_piece, sub_n = evaluated(obj)
    skin = (sub[sub_piece <= 1], sub_n[sub_piece <= 1])
    first = pv.HUG.get(part_id, (len(pv.part_shapes.PARTS[part_id]["keys"]), 0.0))[0]
    n0, name, best, tried = len(cage), obj.name, None, []
    out0 = pv.PART_FIT.get(part_id, (0.0, pv.OUT_MM))
    for gap, more in SEAT_TRIES:
        verts, qd, scale = so.seat_ear(part_id, cage[rings["ear.L"]], None if gap is None else skin, root["length"],
                                       hug=None if gap is None else (first, gap), fit=(out0[0], out0[1] + more))
        mv, mq = so.mirror_ear(verts, qd)
        pts = np.vstack([cage, verts, mv])
        new = []
        for qs, ring, start in ((qd, rings["ear.L"], n0), (mq, rings["ear.R"], n0 + len(verts))):
            new.append(np.array([[int(ring[-i - 1]) if i < 0 else start + i for i in q] for q in qs]))   # slot ids are -(slot + 1)
        both = np.vstack([quads, new[0], new[1]])
        piece = np.concatenate([pieces, np.full(len(new[0]), 2), np.full(len(new[1]), 3)])
        if rv.inverted_edges(both):                                         # the part's winding against the head's hole: turned over
            both[len(quads):] = both[len(quads):, ::-1]
        tmp = make_object(name + "_seat", pts, both, piece, body)
        full, tris, pc, _n = evaluated(tmp)
        cx = crossings(full, tris, pc, {"earL": (2,), "earR": (3,), "headEars": (1, 2, 3), "head": (1,)})
        bpy.data.meshes.remove(tmp.data)
        bad = cx["headEars"] - cx["head"] + cx["earL"] + cx["earR"]
        tried.append([gap, more, int(bad)])
        if best is None or bad < best[0]:
            best = (bad, pts, both, piece, scale, (gap, more))
        if bad == 0:
            break
    bad, pts, both, piece, scale, gap = best
    mesh = obj.data
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)
    out = make_object(name, pts, both, piece, body)
    for side in ("L", "R"):
        out.vertex_groups.new(name=f"socket.ear.{side}").add([int(v) for v in rings[f"ear.{side}"]], 1.0, "REPLACE")
    slots = out.data.attributes.new("k9_socket_slot", "INT", "POINT")      # D-SOCKET-1: 1 = the start vertex (the rings share no vertex)
    values = np.zeros(len(pts), np.int32)
    for side in ("L", "R"):
        values[rings[f"ear.{side}"]] = np.arange(1, so.RING + 1)
    slots.data.foreach_set("value", values)
    report = {"earPart": part_id, "earScale": round(scale, 4), "earLengthMm": round(root["length"], 1), "hugGapMm": gap[0], "standOffMm": gap[1],
              "earCrossingsAtSeat": int(bad), "hugTried": tried, "earRootPhoto": {k: root[k] for k in ("at", "back", "tip", "scaleMmPx", "turnDeg")}}
    m = len(pts[n0:]) // 2                                              # the right ear is the left's mirror, vertex for vertex
    mirror = np.concatenate([mirror, n0 + m + np.arange(m), n0 + np.arange(m)])
    return out, both, piece, pts, mirror, np.vstack([pts[n0:], pts[rings["ear.L"]], pts[rings["ear.R"]]]), report   # the ears' points incl. their rings, for the detail's keep-out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--breed-id", default=None, help="photo folder id (default: the name, lower case, dashed)")
    ap.add_argument("--cams", default=None, help="photo_sheet.py's .json for this dog: the eye patch goes on the photo's eye, "
                    "not the base dog's (a beagle's base eye is 17 mm off; D-HEAD-EARS)")
    ap.add_argument("--neck", type=int, default=396)
    ap.add_argument("--no-detail", action="store_true", help="leave the cage under a plain Subdivision (no Multires)")
    ap.add_argument("--ear-shift", type=int, default=0, help="cells the ear sockets are moved back along the head from the photo's root line "
                    "(negative: forward); retopo_head_ears.py picks it by the gates (D-EAR-SHIFT)")
    ap.add_argument("--ear-part", default="ear-drop", help="a socket breed's catalogue ear (D-HEAD-EARS): ear-drop, ear-pendant, ...")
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
    breed_id = args.breed_id or args.name.lower().replace(" ", "-")
    kind = EAR_TYPE.get(breed_id)
    if kind is None:
        raise SystemExit(f"retopo_head: no ear type for {breed_id} (EAR_TYPE: bat or drop)")
    # a drop-eared target carries no ear tags (thin_ears grows from them): its ears are found below, from the side
    no_ears = {s: np.zeros(len(target.data.vertices), bool) for s in "LR"}
    tg = head_target(target, ring_c, ring_n, ears=None if kind == "bat" else no_ears)
    eyeball = pts0[np.unique([v for p in body.data.polygons if body.data.attributes["k9_piece"].data[p.index].value == 5 for v in p.vertices])]
    eye_l = eyeball[eyeball[:, 0] > 0].mean(0)
    eye_l = nearest(tg["skin"], [eye_l])[0]
    eye_gaze = None                    # (point, normal) of the photo's eye on the skin, with --cams
    if args.cams:
        eye_gaze = photo_eye(tg["skin"], breed_id, args.cams)
        eye_l = eye_gaze[0]
    body_pts, body_quads, ring_new = cut_body(body, ring)
    # The fitted body is only symmetric to ~0.013 mm on a breed (Beagle: make_dog_v2's key passes): made exact here, once, so
    # every later mirror pairing (and the symmetry gate) holds at its tight tolerance; the tolerance is not loosened instead.
    body_pts = 0.5 * (body_pts + body_pts[mirror_by_tree(body_pts, 0.05)] * (-1, 1, 1))

    if kind == "bat":
        outline = photo_ear(breed_id)
        if outline is None:
            raise SystemExit(f"retopo_head: no front photo ear outline for {args.name} (masks.npz + ear landmarks)")
        # The ear stands on the skull UNDER it, which the target does not have (its ear runs on into the head as a
        # thick root ridge): so the ear is built twice, first on the target's skin, then on the skull that skin
        # makes once the first ear's cover is laid as a membrane (head_target covered). The head is laid and fitted
        # on that skull; the box and the eye stay the uncovered target's (the face does not move when ears change).
        skull = tg["skin"]
        for _ in range(EAR_PASSES):
            ep, eq, designed = build_ear(tg["earPoints"]["L"], tg["seed"], skull, tg["height"], outline)
            if outward(ep, eq) < 0:
                eq = eq[:, ::-1]
            ears = {"L": (ep, eq), "R": (ep * (-1, 1, 1), eq[:, ::-1])}     # the right ear is the left's mirror
            fit_tg = head_target(target, ring_c, ring_n, ear_cover(coords(target.data), [ears["L"], ears["R"]]))
            skull = fit_tg["skin"]
    elif kind == "socket":
        # No ear is built (D-HEAD-EARS): the head is fitted to the target with its ear flaps taken off (socket_target), and
        # the catalogue ear is seated on the sockets afterwards. Where the ear goes comes from the side photo.
        root = photo_ear_root(breed_id, tg["skinPoints"], eye_l)
        fit_tg, tg = socket_target(target, ring_c, ring_n, root["at"][0] - SOCKET_LIPS)
        ears, designed = {}, np.zeros((0, 3))
    else:
        # A drop ear is found from the side (no tag reaches below the crown); what it covers is known from that
        # map, so the skull under it is made once and the ear built on it once (no second pass: ear_cover would
        # keep the fat flap's inner face, 15 mm in, as skin, and the head would be fitted onto it).
        tp = coords(target.data)
        found, ear_v, face_v, laid = drop.find(tp, tg["seed"], ring_c, ring_n)
        tg = head_target(target, ring_c, ring_n, ears=ear_v)
        fit_tg = head_target(target, ring_c, ring_n, ears=ear_v, laid=laid)
        for t_ in (tg, fit_tg):                                     # the ear gate's target: the ear's outer face
            t_["earPoints"] = {s: tp[face_v[s]] for s in "LR"}
        ep, eq, designed = build_drop_ear(found["L"], tg["seed"], fit_tg["skin"], tg["height"])
        if outward(ep, eq) < 0:
            eq = eq[:, ::-1]
        ears = {"L": (ep, eq), "R": (ep * (-1, 1, 1), eq[:, ::-1])}
    designed = {"L": designed, "R": designed * (-1, 1, 1)} if kind != "socket" else {}
    lo, hi = tg["skinPoints"].min(0), tg["skinPoints"].max(0)
    if kind == "socket":
        # The side map leaves the flaps' ragged lower ends at the neck plane in the skin (Beagle: x to 88 mm for a skull 58 wide);
        # they would set the box's width, and its lower outer cells, over no head at all, all land on the jaw's ridge (shards).
        # So the width is read from the skin that clears the plane.
        sp = tg["skinPoints"]
        clear = sp[(sp - ring_c) @ ring_n > SOCKET_CLEAR]
        lo[0], hi[0] = clear[:, 0].min(), clear[:, 0].max()
    lo[0], hi[0] = -max(-lo[0], hi[0]), max(-lo[0], hi[0])             # symmetric about x = 0
    counts = (args.n, max(2, round(args.n * (hi[1] - lo[1]) / (hi[0] - lo[0]))), args.n)
    box_pts, hq, hmirror, rim, eye_rims, unit, sockets = box_layout(counts, lo, hi, ring_c, eye_l, root["at"] if kind == "socket" else None,
                                                                          eye_gaze is not None and abs(eye_gaze[1][0]) > abs(eye_gaze[1][1]), args.ear_shift)
    # two heads from the same box: on the target as it is (the face) and on the skull under the ears
    hold = np.concatenate(eye_rims) if eye_gaze is not None else ()    # the photo's eye is placed: its rims keep their seeds
    face_seeds = seed(box_pts, unit, tg["skin"], tg["seed"], lo, hi, eye_gaze)
    if eye_gaze is not None:
        face_seeds = centre_rims(face_seeds, eye_rims, eye_gaze[0], tg["skin"])
    face_pts, _ = lay_head(face_seeds, box_pts, hq, hmirror, rim, ring_pts, tg["skin"], hold)
    fit_seeds = seed(box_pts, unit, fit_tg["skin"], fit_tg["seed"], lo, hi, eye_gaze)
    if eye_gaze is not None:
        fit_seeds = centre_rims(fit_seeds, eye_rims, eye_gaze[0], fit_tg["skin"])
    head_pts, rim = lay_head(fit_seeds, box_pts, hq, hmirror, rim,
                             ring_pts, fit_tg["skin"], hold)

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
    for s, p in ((("L", 2), ("R", 3)) if ears else ()):
        ear_ids[s] = len(pts) + np.arange(len(ears[s][0]))
        quads.append(ears[s][1] + len(pts))
        pieces.append(np.full(len(ears[s][1]), p))
        pts = np.vstack([pts, ears[s][0]])
    quads, pieces = np.vstack(quads), np.concatenate(pieces)
    # 0.05 mm, not 1 mm/1000: the fitted body's neck is only symmetric to ~0.013 mm after make_dog_v2's key passes (Beagle); the
    # symmetrize rounds then make the pair exact, so nothing larger than that moves
    mirror_all = mirror_by_tree(pts, 0.05)
    # The head's pairs are the box's own, not the tree's: two cage vertices the fit lays on one target point (Beagle: the
    # jaw's underside, 4 within 0.05 mm) pair crosswise by distance, and symmetrize then leaves them 0.2-0.5 mm off.
    if kind == "socket":
        mirror_all[head_index] = head_index[hmirror]
    obj = make_object(f"{args.name}_r1", pts, quads, pieces, body)

    head_ids = nb + np.arange(len(free))
    # The face must not move when the ears change (the owner judged it): the head is fitted twice, on the target
    # as it is and on the skull under the ears (ear_cover), and each vertex takes the second as far as it is
    # near an ear (near_weight over EAR_BLEND mm). Fitted once on the covered skull, the face moved 0.2 mm mean,
    # 3.5 mm at the cheek: the fit's averaged move field couples the whole head.
    start = coords(obj.data)
    face = start.copy()
    face[head_ids] = face_pts[free]
    fitted = []
    for p0, t_ in ((face, tg), (start, fit_tg)):
        obj.data.vertices.foreach_set("co", p0.ravel())
        obj.data.update()
        fitted.append(fit_limit(obj, head_ids, ear_ids, mirror_all, t_["skin"], t_["skinPoints"][::3], designed))
    ear_all = (head_pts[np.concatenate([sockets["ear.L"], sockets["ear.R"]])] if kind == "socket"
               else np.vstack([designed["L"], designed["R"]]))
    d = np.array([np.linalg.norm(ear_all - p, axis=1).min() for p in fitted[1][head_ids]])
    w = rv.near_weight(d, *EAR_BLEND)[:, None]
    pts = fitted[1].copy()
    pts[head_ids] = w * fitted[1][head_ids] + (1 - w) * fitted[0][head_ids]
    pts = rv.symmetrize(pts, mirror_all)
    # Head and body from two runs (mv_head_target.py): the side run's neck is thicker than the mv head's (its
    # throat 20-30 mm further forward at the ring), and welded as is the throat stood out under the jaw as a
    # ledge (Labrador). So the BODY's neck is brought to the mv neck: the ring moves onto the mv skin straight
    # across the neck, the body behind it follows, fading over NECK_EASE mm (rv.neck_ease). Carrying the head
    # out to the body's ring instead kept the ledge (the mv throat's shape stayed, only moved); a membrane over
    # the zone flattened the back of the skull. One run (French Bulldog): nothing moves.
    neck_keep, report_neck = [], {}
    if target.get("k9_head_from"):
        gap = np.zeros_like(ring_pts)
        for k, q in enumerate(ring_pts):
            # straight in across the neck, not the nearest point: from the throat's ring point the nearest mv
            # skin was the jaw's underside, and the collar stayed
            r = (q - ring_c) - ((q - ring_c) @ ring_n) * ring_n
            r /= np.linalg.norm(r)
            o = q + ring_n * NECK_PROBE                           # just ahead: the skin's faces stop at the plane
            hit = fit_tg["skin"].ray_cast(Vector(o + r * 60.0), Vector(-r), 120.0)
            if hit[0] is not None:
                gap[k] = np.array(hit[0]) - o
        body_ids = np.arange(nb)
        pts[body_ids] += rv.neck_ease(pts[body_ids], ring_pts, gap, ring_c, -ring_n, NECK_EASE)
        # then the ring and the head next to it are relaxed toward their neighbours' mean, fading out over
        # NECK_RELAX[0] mm ahead (the body's neck runs up, the mv throat forward: the seam creased)
        band = np.concatenate([ring_new, head_ids])
        w = rv.near_weight((pts[band] - ring_c) @ ring_n, 0.0, NECK_RELAX[0])[:, None] * 0.5
        nbs = rv.neighbours(quads, len(pts))
        for _ in range(NECK_RELAX[1]):
            mean = np.array([pts[list(nbs[i])].mean(0) for i in band])
            pts[band] += w * (mean - pts[band])
            pts = rv.symmetrize(pts, mirror_all)
        neck_keep = [(pts[ring_new], 0.0, NECK_RELAX[0])]
        report_neck = {"neckGapMm": stats(np.linalg.norm(gap, axis=1))}
    obj.data.vertices.foreach_set("co", pts.ravel())
    obj.data.update()
    tg = fit_tg

    untangled = untangle(obj, head_ids, mirror_all, rv.neighbours(quads, len(pts)))
    report_ears = {}
    if kind == "socket":
        rings = {k: head_index[sockets[k]] for k in ("ear.L", "ear.R")}
        obj, quads, pieces, pts, mirror_all, ear_all, report_ears = seat_ears(obj, body, quads, pieces, mirror_all, rings, root, args.ear_part)
        ears = {"L": (None, quads[pieces == 2]), "R": (None, quads[pieces == 3])}
    budget = {"head": int(len(hq)), "earL": int(len(ears["L"][1])), "earR": int(len(ears["R"][1])), "body": int(len(body_quads)),
              "eyeRimVertices": [int(len(r)) for r in eye_rims], "neckRing": NECK_N, "cells": list(counts)}
    report = {"k9": "retopo-head", "breed": args.name, "neck": args.neck, "ears": kind, "earShift": args.ear_shift, "earThinMm": tg["earThinMm"], **report_neck, **report_ears}
    report.update(gates(obj, quads, pieces, tg, mirror_all, tg["height"], ring_c, ring_n, budget, kind == "drop", kind == "socket"))
    report["untangleRounds"] = untangled
    if not args.no_detail:
        report["detail"] = add_detail(obj, tg, ring_c, ring_n, [(ear_all, *DETAIL_EAR)] + neck_keep)
        d = gates(obj, quads, pieces, tg, mirror_all, tg["height"], ring_c, ring_n, budget, kind == "drop", kind == "socket")
        report["detail"].update({k: d[k] for k in ("crossings", "headMm") + (() if kind == "socket" else ("earLMm", "thinnestModelMm", "thinnestAt80mm"))})
    # the inner eye rims and the neck rim, in the r1 object's ids, for R2
    if kind == "socket":
        obj["k9_r1_ears"] = "socket"
        obj["k9_r1_ear_part"] = args.ear_part
        obj["k9_r1_ear_y_cut"] = root["at"][0] - SOCKET_LIPS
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

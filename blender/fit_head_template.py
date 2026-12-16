"""FIT HEAD TEMPLATE - a FINISHED R2 head cage (the Labrador's, which passes R3) laid on another breed by MOVING
VERTICES ONLY (D-HEAD-TMPL): topology, eye rims, lid groups, muzzle loops and the neck rim carry over by index, so the
per-breed box build (retopo_head) and its R2 surgery (retopo_face), which fail differently per breed (D-BREEDS-STOP,
D-ALLDOGS-1), are skipped. One job; it reuses the shared steps and changes none of them.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <breed r2.blend> --python blender/fit_head_template.py -- "<Breed>" --template <lab r2.blend> --cams <ps.json> --out <tmpl_r2.blend>
      e.g. B .tmp/dogbuild/breeds/beagle_r2_v2.blend --python blender/fit_head_template.py -- Beagle
           --template .tmp/dogbuild/earprint/labrador_r2q.blend --cams .tmp/dogbuild/breeds/ps_beagle/ps.json
           --out .tmp/dogbuild/breeds/beagle_tmpl_r2.blend
      or a socket template: --template .tmp/dogbuild/breeds/beagle_r2_v2.blend --template-name Beagle (object Beagle_r2;
      --template-object names another). A breed with no <Breed>_r2 (its R2 failed) runs from its R1 file.
      then rig_face_head.py on <tmpl_r2.blend> (R3). The input file needs <Breed>_body, <Breed>_target, <Breed>_r1
      (its neck ring ids and ear cut) and <Breed>_r2 (replaced: the new cage takes its name and collection).
      Prints one JSON line (the gates).

Steps (one function each):
  1. place_body: the template's body vertices (pieces 0: the same cage_v2 body, the same ids in every R1) take the
     breed's own cage positions, so the neck rim meets the breed's body by construction.
  2. eye_map: each eye block (lid / eye / eyeball groups) moved rigidly and scaled from the template's eye frame
     (lid_geometry.ball_frame) to the photo's (retopo_face.eye_frame); held from then on.
  3. place_head: the rest of the head by fit_v2.mirror_affine on landmarks (neck ring, eyes, nose, crown, chin),
     the skin near each eye taking the eye's similarity (EYE_SOFT: an eye relatively bigger than the template's
     otherwise sits in a hole the affine shrank, 445 crossings), blended into the held body and eyes by fit_v2.smooth_moves; the ears (separate pieces) follow the head (fit_v2.follow).
  4. retopo_head.fit_limit + untangle on the breed's fit skin (socket_target), eyes held; the ears follow again.
  5. gates (as R1 and R2), retopo_head.add_detail (the Multires), gates again.
Traps:
  - Fitting needs a Subdivision, not the template's Multires: Multires does not keep the cage's vertex order, and
    fit_limit reads the subdivided point of cage vertex i at index i.
  - A template without socket rings (the Labrador's built drop ear) carries its own ears with the head's move: they
    come out as shards on another breed (Beagle: 813 ear-vs-head). A socket template (one whose R1 seated catalogue
    ears, e.g. Beagle_r2) holds each 12-vertex ring to a similarity of the skin round it (ring_follow: the ring keeps
    its shape, as a part's root must) and seats the breed's own catalogue ear on it (seat_ears). Every catalogue ear
    has the same 51-vertex, 56-quad cage (parts_v2), so the template's ear vertices are simply given the new ear's
    positions: no new object, the lid and eye groups R3 needs survive.
"""
import argparse
import importlib.util
import json
import os
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rf = load("retopo_face", "retopo_face.py")
rh, rv = rf.rh, rf.rv
fit = load("fit_v2", "fit_v2.py")
lg = load("lid_geometry", "lid_geometry.py")
so = rh.so
pv = rh.so.pv

STIFF = 0.1           # smooth_moves: mm^2 of bend against mm^2 of miss (higher: the blend round eyes and neck reaches further)
LANDMARK_WEIGHT = 6   # each face landmark counts as this many neck-ring points in the affine (24 ring points)
EAR_FOLLOW_K = 8      # fit_v2.follow: nearest head vertices an ear vertex takes its move from
EYE_TURN = True       # eye_map: turn the template's eye to the photo's gaze (False: keep the template's gaze)
EYE_HOLD = 2.2        # photo eye radii from the eye's centre inside which fit_limit and untangle leave the head alone
EYE_SOFT = (1.5, 3.0) # template eye radii from its eye: nearer, the head takes the eye's similarity; past the second, the affine
RING_AROUND = 2       # ring_follow: edge rings of head skin round a socket ring whose move the ring takes


def eye_ids(obj, side):
    names = {g.index for g in obj.vertex_groups if g.name.startswith(("lid.", "eye.", "eyeball.")) and g.name.endswith(side)}
    return np.array(sorted(v.index for v in obj.data.vertices if any(g.group in names for g in v.groups)))


def frame_of(centre, gaze):
    """(centre, gaze, corner axis, up) the way retopo_face.eye_frame builds them from a gaze."""
    a = lg.unit(np.array((1.0, 0.0, 0.0)) - gaze * gaze[0])
    b = np.cross(gaze, a)
    return centre, gaze, a, b if b[2] > 0 else -b


def eye_map(obj, pts, dst, dst_radius, turn):
    """The similarity that takes the template's left ball frame onto `dst` (the photo's left eye frame) and scales its
    radius to `dst_radius`; `turn` False keeps the template's own gaze (only centre and size move). Returns
    (map(points, flip), the template's left ball centre and radius, report). map(p, (-1, 1, 1)) is the right eye's."""
    group = lambda n: pts[[v.index for v in obj.data.vertices if any(obj.vertex_groups[g.group].name == n for g in v.groups)]]
    c, n = lg.ball_frame(group("eyeball.L"), group("eyeball.iris.L"))
    src = frame_of(c, n)
    radius = float(np.linalg.norm(group("eyeball.L") - c, axis=1).mean())
    rot = np.column_stack(dst[1:]) @ np.column_stack(src[1:]).T if turn else np.eye(3)
    s = dst_radius / radius
    return (lambda p, flip: (dst[0] + s * (p * flip - c) @ rot.T) * flip), c, radius, \
        {"scale": round(s, 3), "templateRadiusMm": round(radius, 2), "turnDeg": round(float(np.degrees(np.arccos(np.clip(src[1] @ dst[1], -1, 1)))), 1)}


def landmarks(points, ring, eye_c):
    """Nose tip (frontmost), crown (highest) and chin (lowest ahead of the eye) on the midline, the eyes and the neck ring."""
    mid = points[np.abs(points[:, 0]) < 3.0]
    front = mid[mid[:, 1] < eye_c[1]]
    picks = [mid[mid[:, 1].argmin()], mid[mid[:, 2].argmax()], front[front[:, 2].argmin()], eye_c, eye_c * (-1, 1, 1)]
    return np.vstack(list(ring) + picks * LANDMARK_WEIGHT)


def similarity(src, dst):
    """(s, R, t) of the least-squares similarity dst ~ s R src + t (Umeyama), rows are points."""
    a, b = src - src.mean(0), dst - dst.mean(0)
    u, d, vt = np.linalg.svd(b.T @ a)
    e = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    rot = u @ e @ vt
    s = float((d * np.diag(e)).sum() / (a * a).sum())
    return s, rot, dst.mean(0) - s * src.mean(0) @ rot.T


def ring_follow(before, after, rings, around):
    """Each socket ring moved by the similarity its surrounding skin made from `before` to `after` (the ring keeps its
    shape: it is a catalogue part's root). Returns `after` with the rings set and the worst shape error (mm) of the skin's fit."""
    out, worst = after.copy(), 0.0
    for side, ring in rings.items():
        s, rot, t = similarity(before[around[side]], after[around[side]])
        out[ring] = s * before[ring] @ rot.T + t
        worst = max(worst, float(np.linalg.norm(s * before[around[side]] @ rot.T + t - after[around[side]], axis=1).max()))
    return out, worst


def socket_layout(obj, quads, pieces):
    """A socket template's rings ({side: ids in D-SOCKET-1 slot order}) and each ear's own vertices in seat_ear's order
    (seat_ears appended them that way and R2 keeps their ids); None for a template without sockets."""
    if "socket.ear.L" not in obj.vertex_groups:
        return None
    slot = np.array([d.value for d in obj.data.attributes["k9_socket_slot"].data])
    out = {}
    for side, p in (("L", 2), ("R", 3)):
        gi = obj.vertex_groups[f"socket.ear.{side}"].index
        ring = np.array(sorted((v.index for v in obj.data.vertices if any(g.group == gi for g in v.groups)), key=lambda v: slot[v]))
        own = np.setdiff1d(np.unique(quads[pieces == p]), ring)
        if len(ring) != so.RING or np.ptp(own) != len(own) - 1:
            raise SystemExit(f"fit_head_template: ear.{side} is not a 12-ring and one run of own vertices")
        out[side] = (ring, own)
    return out


def seat_ears(obj, layout, part_id, length):
    """The breed's catalogue ear (socket_ear.seat_ear) written into the template's ear vertices on its rings, the left
    and its mirror; the first of retopo_head.SEAT_TRIES at which no ear crosses itself or the head (else the fewest).
    The right ear's own vertices are the left's mirror in the same order (seat_ears built them so). Returns the report."""
    cage = rh.coords(obj.data)
    sub, _t, sub_piece, sub_n = rh.evaluated(obj)
    skin = (sub[sub_piece <= 1], sub_n[sub_piece <= 1])
    first = pv.HUG.get(part_id, (len(pv.part_shapes.PARTS[part_id]["keys"]), 0.0))[0]
    out0 = pv.PART_FIT.get(part_id, (0.0, pv.OUT_MM))
    (ring_l, own_l), (_ring_r, own_r) = layout["L"], layout["R"]
    best, tried = None, []
    for gap, more in rh.SEAT_TRIES:
        verts, _q, scale = so.seat_ear(part_id, cage[ring_l], None if gap is None else skin, length,
                                       hug=None if gap is None else (first, gap), fit=(out0[0], out0[1] + more))
        pts = cage.copy()
        pts[own_l], pts[own_r] = verts, verts * (-1, 1, 1)
        obj.data.vertices.foreach_set("co", pts.ravel())
        obj.data.update()
        full, tris, pc, _n = rh.evaluated(obj)
        cx = rh.crossings(full, tris, pc, {"earL": (2,), "earR": (3,), "headEars": (1, 2, 3), "head": (1,)})
        bad = int(cx["headEars"] - cx["head"] + cx["earL"] + cx["earR"])
        tried.append([gap, more, bad])
        if best is None or bad < best[0]:
            best = (bad, pts, scale, (gap, more))
        if bad == 0:
            break
    bad, pts, scale, (gap, more) = best
    obj.data.vertices.foreach_set("co", pts.ravel())
    obj.data.update()
    return {"earPart": part_id, "earScale": round(scale, 4), "earLengthMm": round(length, 1), "hugGapMm": gap, "standOffMm": more,
            "earCrossingsAtSeat": bad, "hugTried": tried}


def subdivided(obj):
    for md in list(obj.modifiers):
        obj.modifiers.remove(md)
    md = obj.modifiers.new("Subdivision", "SUBSURF")
    md.levels = md.render_levels = rh.LEVELS


def gate_head(obj, tg, ring_c, ring_n):
    """R1's head crossings, ear vs head and head-to-target distance (retopo_head.gates' own reading)."""
    pts, tris, piece, _n = rh.evaluated(obj)
    c = rh.crossings(pts, tris, piece, {"head": (1,), "earL": (2,), "earR": (3,), "headEars": (1, 2, 3)})
    c["earVsHead"] = c.pop("headEars") - c["head"] - c["earL"] - c["earR"]
    head = pts[((pts - ring_c) @ ring_n > 0) & (piece == 1)]
    sub = rh.BVHTree.FromPolygons([tuple(p) for p in pts], tris[np.isin(piece[tris], (0, 1)).all(1)].tolist())
    there = np.linalg.norm(rh.nearest(tg["skin"], head) - head, axis=1)
    back = np.linalg.norm(rh.nearest(sub, tg["skinPoints"]) - tg["skinPoints"], axis=1)
    return {"crossings": c, "headMm": {"meanP95Max": rh.stats(np.concatenate([there, back])), "dogToTarget": rh.stats(there),
                                       "targetToDog": rh.stats(back)}}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--template", required=True, help="a .blend whose <Template>_r2 passed R3")
    ap.add_argument("--template-name", default="Labrador")
    ap.add_argument("--template-object", default=None, help="the template's cage object (default <template-name>_r2)")
    ap.add_argument("--cams", required=True, help="photo_sheet.py's .json for this breed (the photo eye)")
    ap.add_argument("--breed-id", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    breed_id = args.breed_id or args.name.lower().replace(" ", "-")
    # a breed whose R2 surgery failed has no <Breed>_r2: its R1 gives the body (the same cage_v2 ids) and is kept
    r1 = bpy.data.objects[f"{args.name}_r1"]
    old = bpy.data.objects.get(f"{args.name}_r2") or r1
    target = bpy.data.objects[f"{args.name}_target"]
    with bpy.data.libraries.load(os.path.abspath(args.template), link=False) as (_src, dst):
        dst.objects = [args.template_object or f"{args.template_name}_r2"]
    obj = dst.objects[0]
    for coll in old.users_collection:
        coll.objects.link(obj)

    me = obj.data
    pts = rh.coords(me)
    quads = np.array([p.vertices[:] for p in me.polygons])
    pieces = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    old_q = np.array([p.vertices[:] for p in old.data.polygons])
    old_p = np.array([d.value for d in old.data.attributes["k9_r1_piece"].data])
    if not np.array_equal(quads[pieces == 0], old_q[old_p == 0]):
        raise SystemExit("fit_head_template: the template's body is not the breed's (cage_v2 ids differ)")
    mirror = rh.mirror_by_tree(pts, 0.05)                       # the template's own pairs, kept through every move
    body = np.unique(quads[pieces == 0])
    ears = np.unique(quads[np.isin(pieces, (2, 3))])
    ring = np.array(json.loads(r1["k9_r1_neck_ring"]))
    layout = socket_layout(obj, quads, pieces)
    if layout:                                                   # the rings follow their skin; the ears are seated at the end
        rings = {s: layout[s][0] for s in "LR"}
        nbs = rv.neighbours(quads, len(pts))
        skin_ids = set(np.unique(quads[pieces == 1]).tolist()) - set(ears.tolist())
        around = {}
        for s, r in rings.items():
            grown = set(r.tolist())
            for _ in range(RING_AROUND):
                grown |= {n for v in grown for n in nbs[v] if n in skin_ids}
            around[s] = np.array(sorted(grown - set(r.tolist())))

    # 1. body: the breed's own cage (the neck rim is in it)
    new = pts.copy()
    new[body] = rh.coords(old.data)[body]
    ring_c = new[ring].mean(0)
    ring_n = np.linalg.svd(new[ring] - ring_c)[2][2]
    ring_n = ring_n if ring_n[1] < 0 else -ring_n
    tg, plain = rh.socket_target(target, ring_c, ring_n, old["k9_r1_ear_y_cut"]) if old.get("k9_r1_ears") == "socket" else \
        (rh.head_target(target, ring_c, ring_n), None)

    # 2. eyes: the photo's frame; the template's eye block and the skin round it take its similarity
    marks, seen, views = rf.photo_marks(breed_id, args.cams)
    frame, radius, _theta, said = rf.eye_frame(tg, marks, seen, views, breed_id)
    eye, lab_eye, lab_r, eye_report = eye_map(obj, pts, frame_of(frame[0], frame[1]), radius, EYE_TURN)
    held = np.concatenate([eye_ids(obj, s_) for s_ in "LR"])
    for flip in (np.ones(3), np.array((-1.0, 1, 1))):
        ids = held[np.sign(pts[held, 0]) == flip[0]]
        new[ids] = eye(pts[ids], flip)

    # 3. head: landmark affine, eased into the eyes' similarity near them, blended into the held body and eyes
    head = np.setdiff1d(np.unique(quads[pieces == 1]), np.concatenate([body, held]))
    sp = tg["skinPoints"]
    m = fit.mirror_affine(landmarks(pts[np.unique(quads[pieces == 1])], pts[ring], lab_eye),
                          landmarks(sp[(sp - ring_c) @ ring_n > 0], new[ring], frame[0]))
    want = fit.apply(m, pts[head])
    for flip in (np.ones(3), np.array((-1.0, 1, 1))):
        w = rv.near_weight(np.linalg.norm(pts[head] - lab_eye * flip, axis=1), *(lab_r * np.array(EYE_SOFT)))[:, None]
        want = w * eye(pts[head], flip) + (1 - w) * want
    moves = new - pts
    moves[head] = want - pts[head]
    edges = np.array(sorted({tuple(sorted((q[i], q[(i + 1) % 4]))) for q in quads.tolist() for i in range(4)}))
    free = np.zeros(len(pts), bool)
    free[head] = True
    moves = fit.smooth_moves(moves, free, free.astype(float), edges, STIFF)
    new[head] = pts[head] + moves[head]
    new[ears] = pts[ears] + fit.follow(pts[head], moves[head], pts[ears], EAR_FOLLOW_K)
    if layout:
        new, ring_err = ring_follow(pts, new, rings, around)
    new = rv.symmetrize(new, mirror)
    me.vertices.foreach_set("co", new.ravel())
    me.update()
    subdivided(obj)

    # 4. fit and untangle, the eyes held; the ears follow the head's move
    before = new.copy()
    # the skin round each eye is held too: drawn onto the target's (Hunyuan's closed lids) it fell into the ball (900 crossings)
    near = np.min([np.linalg.norm(new[head] - frame[0] * f, axis=1) for f in ((1, 1, 1), (-1, 1, 1))], axis=0)
    moved = head[near > EYE_HOLD * radius]
    if layout:                                                   # the rings are held, then follow their skin
        moved = np.setdiff1d(moved, np.concatenate(list(rings.values())))
    rh.fit_limit(obj, moved, {}, mirror, tg["skin"], tg["skinPoints"][::3], {})
    rounds = 0
    for _ in range(2 if layout else 1):                          # untangle, the rings following; once more for what that crossed
        rounds += rh.untangle(obj, moved, mirror, rv.neighbours(quads, len(pts)))
        after = rh.coords(me)
        after[ears] = before[ears] + fit.follow(before[head], after[head] - before[head], before[ears], EAR_FOLLOW_K)
        if layout:
            after, ring_err = ring_follow(before, after, rings, around)
        after = rv.symmetrize(after, mirror)
        me.vertices.foreach_set("co", after.ravel())
        me.update()
    seat = {}
    if layout:
        part = r1.get("k9_r1_ear_part", "ear-drop")
        root = rh.photo_ear_root(breed_id, plain["skinPoints"], rh.photo_eye(plain["skin"], breed_id, args.cams)[0])
        seat = seat_ears(obj, layout, part, root["length"])
        seat["ringFitMm"] = round(ring_err, 3)
        after = rh.coords(me)

    # 5. gates, the detail, gates again
    eyes = {"radiusMm": round(radius, 2), "centre": np.round(frame[0], 1).tolist(), **said, **eye_report}
    report = {"k9": "fit-head-template", "breed": args.name, "template": obj.name, "untangleRounds": rounds, **seat}
    report.update(rf.gates(obj, quads, pieces, mirror, tg, eyes, socket=bool(layout)))
    report.update(gate_head(obj, tg, ring_c, ring_n))
    # the held skin round the eyes gets no detail either: it is not on the target, whose closed lids the detail would lay over it
    # (10 head crossings by the lids at rest, and R3's blink then stopped 3 mm short)
    inside = rf.cut_surface(obj, quads, pieces, np.concatenate([held, head[near <= EYE_HOLD * radius]]))
    keep = [(after[ears], *rh.DETAIL_EAR), (inside, *rf.DETAIL_KEEP_OUT)]
    if target.get("k9_head_from"):
        keep.append((after[ring], 0.0, rh.NECK_RELAX[0]))       # R1's two-run neck seam stays smooth
    report["detail"] = rh.add_detail(obj, tg, ring_c, ring_n, keep)
    d = rf.gates(obj, quads, pieces, mirror, tg, eyes, socket=bool(layout))
    report["detail"].update({k: d[k] for k in ("eyeballSkin", "eyeballClearMm")}, **gate_head(obj, tg, ring_c, ring_n))

    name = f"{args.name}_r2"
    if old is r1:
        r1.hide_render = r1.hide_viewport = True                 # kept: R3 and the all-dogs file take <Breed>_r2
    else:
        bpy.data.objects.remove(old)
    obj.name, obj.data.name = name, name
    obj.hide_render = obj.hide_viewport = False
    obj["k9_template"] = args.template_name
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.out), compress=True)
    print(json.dumps(report))


if __name__ == "__main__":
    main()

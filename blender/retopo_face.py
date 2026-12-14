"""RETOPO FACE - plan step R2 (DECISIONS D-FACE-R2): the eyes and the mouth cut into a retopologised head (R1,
retopo_head.py). Open round eyes at the photo's place and size with lid loops, a socket and a separate eyeball;
a mouth line under the flews with the cavity (lip roll, palate and floor, throat) and a tongue shell; lips closed
at rest. No rig (R3).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <r1.blend> --python blender/reference/photo_sheet.py -- "<Breed>" <id> <prefix> --show "<Breed>_r1"   (the cameras)
  B <r1.blend> --python blender/retopo_face.py -- "<Breed>" --out <r2.blend> --cams <prefix>.json [--breed-id id] [--lip 0.5]
      Prints one JSON line (the gates); saves <r2.blend> with `<Breed>_r2` (cage + Subdivision, then the
      target's detail as a Multires away from the cut), for reference/photo_sheet.py --show "<Breed>_r2".

What it does (one function each):
  1. eye_frame: the eye's place from the photos (the eye landmark triangulated through the photo sheet's cameras,
     photo_marks), carried onto the target's skin; its opening from the head-front photo (face_cut.opening_mm);
     the gaze forward and a little out (EYE_GAZE).
  2. cut_eye: the R1 eye patch (k9_r1_eye_rims: a 3 x 2 patch inset twice) is opened; its two inset rings
     become the outer lid and the supporting loop on face_v2's lens rings (the v2 base's lid rule, D-FACE-1),
     then the margin, the inner lid, the socket wall and its 3 x 2 back cap are grown; the eyeball is face_v2's
     quad sphere (iris group). Groups as the base names them (lid.upper.L, lid.margin.upper.L, eye.socket.L, ...).
  3. cut_mouth: the edge loop at the lip line (`--lip`, share of the nose-to-chin drop) round the front to the
     mouth corners (MOUTH_CORNER: under the eye), the band under it deleted (face_cut.band_below), the lower lip
     drawn in under the upper (LIP_TUCK), the cavity grown (face_cut.cavity_rings) and closed; a tongue shell
     (face_cut.tongue_rings) on its floor. Groups mouth.upper / mouth.lower / tongue.ring.k.
  4. gates: all quads, watertight skin, symmetry, crossings (skin, each eyeball and the tongue against the skin
     and themselves), eyeball clearance to the lids at rest, the tongue in its cavity.
Traps:
  - face_v2 reads its eye size from module globals (EYE_R, EYE_THETA); this file loads its OWN copy of face_v2
    and sets them there, so the v2 base's builds never see this dog's eye.
  - The target's eyes are half shut: the detail (retopo_head.add_detail) is kept off the eyes and the mouth
    (DETAIL_KEEP_OUT), or the Multires lays Hunyuan's closed lids back over the opened eye.
"""
import argparse
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rh = load("retopo_head", os.path.join(HERE, "retopo_head.py"))
rv = rh.rv
fc = load("face_cut", os.path.join(HERE, "face_cut.py"))
cage_v2 = load("cage_v2", os.path.join(HERE, "base_v2", "cage_v2.py"))
fv = load("face_v2_r2", os.path.join(HERE, "base_v2", "face_v2.py"))    # this dog's own copy (see Traps)
pf = rh.pf

PIECE = {"face": 1, "eyeballs": 4, "tongue": 5}   # k9_r1_piece codes past R1's 0 body, 1 head, 2/3 ears
EYE_R_SHARE = 1.25                # eyeball radius over the opening's half width (the opening ~53 deg of the ball)
EYE_GAZE = (0.25, -1.0, 0.0)      # the left eye's gaze before the skin's normal is added (EYE_SKIN of it): forward, a little out
EYE_SKIN = 0.35
SOCKET_DOME = 1.2                 # cut_eye: the socket's back cap domed this share of the ball's radius behind its wall
EYE_ROOM = 2.0                    # cut_eye: mm past the socket wall's sphere the rest of the head is kept
EYE_PROUD = 1.0                   # mm the ball's front stands BEHIND the target's skin point (the closed lid's bulge)
MOUTH_CORNER = 1.0                # the mouth corner's depth behind the nose, share of the eye's (side photo: under the eye)
LIP_TUCK = (0.0, 1.5)             # mm the lower lip is drawn in and down from the upper one (closed: never touching)
CAVITY = ((0.12, 2.0, -1.5, 0.93), (0.45, 7.0, -1.5, 0.8), (0.85, 8.0, -1.5, 0.6))   # face_cut.cavity_rings steps (face_v2's)
TONGUE_LIFT = 1.0                 # mm between the floor's midline and the tongue's underside
TONGUE_SHARE = (0.25, 0.7)
TONGUE_HALF = 1.6                 # mm, the tongue's half thickness        # the tongue from-to, shares of the way from the lips' front to the throat point
TONGUE_WIDTH = 0.35                # the tongue's half width, share of the floor's half width
DETAIL_KEEP_OUT = (4.0, 10.0)     # add_detail: mm from a cut vertex: no detail nearer, full past the second


def photo_marks(breed_id, cams_path):
    """{name: 3D point} of the photo landmarks (eye.L, nose, chin) triangulated through the cameras the photo
    sheet solved on this dog (photo_sheet.py writes them into its <prefix>.json), and those cameras."""
    views = pf.load_views(breed_id)
    got = json.load(open(cams_path))["views"]
    seen = {v: {"cam": (np.array(c["cam"][0]), c["cam"][1], np.array(c["cam"][2]))} for v, c in got.items() if v in views and "cam" in c}
    return pf.triangulate({v: views[v] for v in seen}, seen, ["eye.L", "nose", "chin"]), seen, views


def eye_frame(tg, marks, seen, views, breed_id):
    """(frame (centre, gaze, corner axis, up), radius, (theta along, up), report) of the left eye: the photo's eye
    landmark (triangulated) carried straight back onto the target's skin, the gaze forward and a little out
    (EYE_GAZE plus EYE_SKIN of the skin's normal), the opening's size from the head-front photo's camera."""
    x, _, z = marks["eye.L"]
    hit = tg["skin"].ray_cast(Vector((x, marks["eye.L"][1] - 60.0, z)), Vector((0.0, 1.0, 0.0)), 200.0)
    point, normal = np.array(hit[0]), np.array(hit[1])
    n = fv.unit(EYE_SKIN * normal + np.array(EYE_GAZE))
    a = fv.unit(np.array((1.0, 0.0, 0.0)) - n * n[0])
    b = np.cross(n, a)
    b = b if b[2] > 0 else -b
    w, h = fc.opening_mm(fc.EYE_OPEN_PX[breed_id], views["head-front"]["k"], seen["head-front"]["cam"][1])
    radius = EYE_R_SHARE * w
    theta = fc.eye_angles(radius, w, h)
    return (point - n * (radius + EYE_PROUD), n, a, b), radius, theta, {"landmark": np.round(marks["eye.L"], 1).tolist(),
                                                                       "openingMm": [round(2 * w, 1), round(2 * h, 1)]}


def cut_eye(cg, rim, frame, side):
    """Open the R1 eye patch inside `rim` and build the lids, socket and eyeball (fv must hold this eye's size)."""
    quads = np.array([f for f in cg.faces if f is not None])
    pts = np.array(cg.co)
    patch, ring1 = fc.ring_inside(quads, rim)
    if len(patch) != 6:
        raise SystemExit(f"cut_eye: the eye patch has {len(patch)} quads, not the R1 3 x 2")
    alive = [i for i, f in enumerate(cg.faces) if f is not None]
    for f in patch:
        cg.faces[alive[f]] = None
    lens = lambda over, scale, beta=None: fv.lens_ring(frame, fv.EYE_R + over, fv.EYE_THETA[1] * scale, beta)
    order = rv.pair_rim(pts[rim], lens(*fv.LID_RINGS[1]))
    rings = [list(np.asarray(ring1)[order]), list(np.asarray(rim)[order])]
    cg.place(rings[0], lens(*fv.LID_RINGS[0]))
    cg.place(rings[1], lens(*fv.LID_RINGS[1]))
    margin_beta = np.radians(fv.lid_pivot()[1])
    for k in (2, 3):
        over, scale = fv.LID_RINGS[k]
        ring, _ = cg.grow(rings[-1], lens(over, scale, margin_beta - fv.INNER_TUCK if k == 3 else None), "face")
        rings.append(ring)
    wall, _ = cg.grow(rings[-1], fv.lid_ring(frame, fv.EYE_R + fv.SOCKET_OVER, 0.0, fv.SOCKET_THETA), "face")
    # the back cap domed further than face_v2's 0.7 R: a subdivided cube-sphere ball keeps only ~0.83 of R, but
    # the cap's middle came in to 7 mm of a 9 mm ball's centre and cut it (206 ball-skin pairs)
    grid, _ = cg.cap_grid(wall, 3, 2, "face", corner=0, bulge=-frame[1] * fv.EYE_R * SOCKET_DOME)
    s = "L" if side > 0 else "R"
    upper, lower = range(1, fv.EYE_SLOTS // 2), range(fv.EYE_SLOTS // 2 + 1, fv.EYE_SLOTS)
    share = (0.85, 1.0, 1.0, 1.0)                 # face_v2.add_eye's: how much of the lid's turn each ring takes
    for name, slots in (("upper", upper), ("lower", lower)):
        cg.tag(f"lid.{name}.{s}", [r[i] for r in rings for i in slots], [w for w in share for _ in slots])
        cg.tag(f"lid.margin.{name}.{s}", [rings[2][i] for i in slots])
    cg.tag(f"eye.socket.{s}", wall + [x for row in grid for x in row if x is not None])
    cg.tag(f"eye.lid-faces.{s}", [x for r in rings[:3] for x in r])
    fv.add_eyeball(cg, frame, side)
    # Room for the socket: the R1 skin round the eye is the target's, laid over half-shut lids further out; the
    # photo's eye sits deeper in the face's turn, and its ball and socket wall stood out through the temple
    # (201 skin crossings, 295 ball-skin). Every other head vertex nearer the ball's centre than the socket
    # wall plus EYE_ROOM is pushed straight out to that distance.
    lids = {x for r in rings for x in r} | set(wall) | {x for row in grid for x in row if x is not None}
    room = fv.EYE_R + fv.SOCKET_OVER + EYE_ROOM
    head = {v for f, p in zip(cg.faces, cg.piece) if f is not None and p in (1, "face") for v in f} - lids
    for v in head:
        d = cg.co[v] - frame[0]
        if np.linalg.norm(d) < room:
            cg.co[v] = frame[0] + d * room / np.linalg.norm(d)
    return rings


def mouth_loop(cg, head_ids, lip_share, eye_y):
    """(loop corner R -> corner L, lower row) of the mouth: the head's front midline vertex nearest the lip
    line (lip_share of the way from the nose tip down to the chin), walked along its edge loop both ways
    until a vertex lies MOUTH_CORNER of the eye's depth behind the nose."""
    pts = np.array(cg.co)
    quads = np.array([f for f in cg.faces if f is not None])
    mid = [i for i in head_ids if abs(pts[i][0]) < 1e-3]
    nose = min(mid, key=lambda i: pts[i][1])
    front = [i for i in mid if pts[i][1] < pts[nose][1] + 0.5 * (eye_y - pts[nose][1]) and pts[i][2] < pts[nose][2]]
    chin = min(front, key=lambda i: pts[i][2])
    lip_z = pts[nose][2] - lip_share * (pts[nose][2] - pts[chin][2])
    start = min(front, key=lambda i: abs(pts[i][2] - lip_z))
    corner_y = pts[nose][1] + MOUTH_CORNER * (eye_y - pts[nose][1])
    nb = rv.neighbours(quads, len(pts))
    walks = []
    for side in (1, -1):
        nxt = max(nb[start], key=lambda j: side * pts[j][0] - 2 * abs(pts[j][2] - pts[start][2]))
        walks.append(fc.edge_loop(quads, start, nxt, lambda v: pts[v][1] < corner_y))
    loop = walks[1][::-1] + walks[0][1:]
    below = lambda q: pts[q][:, 2].mean() < np.mean([pts[v][2] for v in q if v in set(loop)])
    band, lower = fc.band_below(quads, loop, below)
    alive = [i for i, f in enumerate(cg.faces) if f is not None]
    for f in band:
        cg.faces[alive[f]] = None
    return loop, list(lower), {"nose": int(nose), "chin": int(chin), "lipZ": round(float(lip_z), 1), "cornerY": round(float(corner_y), 1),
                               "loopVertices": len(loop)}


def cut_mouth(cg, loop, lower):
    """Lower lip drawn in under the upper, the cavity rings grown and closed, the tongue laid on its floor."""
    pts = np.array(cg.co)
    # the lip line evened: the R1 row zigzags over the target's flews (+-1.5 mm, slot to slot), and the lips cut
    # along it read as a row of teeth; its height becomes a parabola in x through the same points
    xs, zs = pts[loop][:, 0], pts[loop][:, 2]
    coef = np.polyfit(xs ** 2, zs, 2)
    for v, x in zip(loop, xs):
        cg.co[v][2] = np.polyval(coef, x * x)
    pts = np.array(cg.co)
    centre_y = pts[loop][:, 1].max() + 20.0                   # behind the corners: "inward" at the front is back
    for k, (u, l) in enumerate(zip(loop, lower)):
        p = pts[u]
        inward = fv.unit(np.array((-p[0], centre_y - p[1], 0.0)))
        cg.co[l] = p + inward * LIP_TUCK[0] - np.array((0.0, 0.0, LIP_TUCK[1]))
    ring = ring_lips = list(loop) + list(lower)[::-1]
    corner_y = pts[loop[0]][1]
    lip_z = float(np.mean([pts[v][2] for v in loop]))
    rings = []
    for r_pts in fc.cavity_rings(np.array([cg.at(x) for x in ring]), len(loop), corner_y, lip_z, CAVITY):
        ring, _ = cg.grow(ring, r_pts, "face")
        rings.append(ring)
    cg.cap_grid(ring, len(loop) - 1, 1, "face", corner=0, bulge=(0, 3.0, 0))
    half = len(loop)
    slot_w = lambda i: min(1.0, min(i, half - 1 - i) / 3.0)   # 0 at the corners (face_v2.add_mouth's, 3 slots: a short mouth)
    cg.tag("mouth.upper", list(loop) + [r[i] for r in rings for i in range(half)], [1.0] * half + [w for w in (0.6, 0.3, 0.1) for _ in range(half)])
    cg.tag("mouth.lower", list(lower) + [r[i] for r in rings for i in range(half, 2 * half)],
           [slot_w(i) for i in range(half)] + [slot_w(2 * half - 1 - i) for r in rings for i in range(half, 2 * half)])
    # the tongue: from behind the lips toward the throat, lying on the floor's midline (its height read off the
    # floor rings there: one height for the whole mouth put it above the dipping front lip, 52 crossings)
    mid = half + (half - 1 - half // 2)                       # the floor's midline slot in each ring
    floor_mid = np.array([cg.at(r[mid]) for r in [ring_lips] + rings])
    floor = np.array([cg.at(x) for r in rings[1:] for x in r[half:]])
    front_y, back_y = floor_mid[1, 1], floor_mid[-1, 1]
    order = np.argsort(floor_mid[:, 1])
    stations = []
    for share in np.linspace(TONGUE_SHARE[0], TONGUE_SHARE[1], 5)[::-1]:
        y = front_y + share * (back_y - front_y)
        z = np.interp(y, floor_mid[order, 1], floor_mid[order, 2]) + TONGUE_HALF + TONGUE_LIFT
        width = 0.5 * np.ptp(floor[:, 0]) * TONGUE_WIDTH   # the floor rises to the corners: a wider tongue met it
        stations.append((y, z, width * (0.8 + 0.2 * (1 - share)), TONGUE_HALF))
    tongue = []
    for k, r_pts in enumerate(fc.tongue_rings(stations)):
        if tongue:
            ids, _ = cg.grow(tongue[-1], r_pts, "tongue")
        else:
            ids = cg.add(r_pts)
        tongue.append(ids)
        cg.tag(f"tongue.ring.{k}", ids)
    cg.cap_grid(tongue[0], 2, 2, "tongue", corner=1, bulge=(0, 3, 0))
    cg.cap_grid(tongue[-1], 2, 2, "tongue", corner=1, bulge=(0, -3, 0))
    return rings


def oriented(faces, pieces, co):
    """Each piece group wound outward on its own (cage_v2.orient per closed part): skin, each eyeball, tongue."""
    faces, pieces = [list(f) for f in faces], np.asarray(pieces)
    groups = [np.isin(pieces, (0, 1))] + [pieces == p for p in (2, 3, 5)]
    eyes = np.nonzero(pieces == 4)[0]
    if len(eyes):
        x = np.array([np.mean([co[v][0] for v in faces[f]]) for f in eyes])
        for s in (1, -1):
            m = np.zeros(len(faces), bool)
            m[eyes[np.sign(x) == s]] = True
            groups.append(m)
    for m in groups:
        ids = np.nonzero(m)[0]
        if len(ids):
            for i, f in zip(ids, cage_v2.orient([faces[i] for i in ids], co)):
                faces[i] = list(f)
    return np.array(faces)


def gates(obj, quads, pieces, mirror, tg, eyes):
    pts, tris, piece, normals = rh.evaluated(obj)
    cage = rh.coords(obj.data)
    out = {"allQuads": bool(quads.shape[1] == 4), "quads": {k: int((pieces == p).sum()) for k, p in
                                                               (("body", 0), ("head", 1), ("earL", 2), ("earR", 3), ("eyeballs", 4), ("tongue", 5))}}
    out["skinOpenEdges"] = rv.open_edges(quads[np.isin(pieces, (0, 1))])
    out["skinInvertedEdges"] = rv.inverted_edges(quads[np.isin(pieces, (0, 1))])
    for p, name in ((4, "eyeballs"), (5, "tongue")):
        out[f"{name}OpenEdges"] = rv.open_edges(quads[pieces == p])
    out["crossings"] = rh.crossings(pts, tris, piece, {"skin": (0, 1), "earL": (2,), "earR": (3,), "eyeballs": (4,), "tongue": (5,)})
    # the shells against the skin: an eyeball through a lid, the tongue through the floor or the chin
    skin_tree = rh.BVHTree.FromPolygons([tuple(p) for p in pts], tris[np.isin(piece[tris], (0, 1)).all(1)].tolist())
    for p, name in ((4, "eyeballSkin"), (5, "tongueSkin")):
        shell = rh.BVHTree.FromPolygons([tuple(x) for x in pts], tris[(piece[tris] == p).all(1)].tolist())
        out[name] = len(skin_tree.overlap(shell))
    out["symmetryMm"] = round(float(np.abs(cage[mirror] * (-1, 1, 1) - cage).max()), 5)
    # eyeball clearance at rest: the subdivided ball's surface to the nearest lid / socket point (mm)
    ball = pts[piece == 4]
    clear = [float(np.linalg.norm(np.array(skin_tree.find_nearest(Vector(b))[0]) - b)) for b in ball]
    out["eyeballClearMm"] = round(min(clear), 3)
    # the tongue in its mouth: each tongue vertex's nearest skin must be the cavity's (the mouth groups, carried
    # onto the subdivided mesh), not the chin or the cheek it would show through. (An inside-the-skin test is
    # wrong here: the cavity is open to the air through the lips, so a tongue in it is OUTSIDE the solid.)
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = ev.to_mesh()
    names = {g.index for g in obj.vertex_groups if g.name.startswith("mouth.")}
    cavity = np.array([any(e.group in names for e in v.groups) for v in m.vertices])
    ev.to_mesh_clear()
    skin_tris = tris[np.isin(piece[tris], (0, 1)).all(1)]
    out["tongueOffCavity"] = int(sum(1 for t in pts[piece == 5] if not cavity[skin_tris[skin_tree.find_nearest(Vector(t))[2]]].any()))
    out["eyes"] = eyes
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--breed-id", default=None)
    ap.add_argument("--lip", type=float, default=0.5, help="lip line: share of the nose-tip-to-chin drop")
    ap.add_argument("--cams", required=True, help="photo_sheet.py's <prefix>.json of the R1 build (its solved cameras)")
    ap.add_argument("--no-detail", action="store_true")
    args = ap.parse_args(argv)
    breed_id = args.breed_id or args.name.lower().replace(" ", "-")
    r1 = bpy.data.objects[f"{args.name}_r1"]
    target = bpy.data.objects[f"{args.name}_target"]
    me = r1.data                                              # the Multires base: the R1 cage
    pts = rh.coords(me)
    quads = np.array([p.vertices[:] for p in me.polygons])
    pieces = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    rims = json.loads(r1["k9_r1_eye_rims"])
    neck = json.loads(r1["k9_r1_neck_ring"])
    ring_c = pts[neck].mean(0)
    ring_n = np.linalg.svd(pts[neck] - ring_c)[2][2]
    ring_n = ring_n if ring_n[1] < 0 else -ring_n
    ears = []
    for p in (2, 3):
        q = quads[pieces == p]
        ids, inv = np.unique(q, return_inverse=True)
        ears.append((pts[ids], inv.reshape(q.shape)))
    tg = rh.head_target(target, ring_c, ring_n, rh.ear_cover(rh.coords(target.data), ears))

    cg = cage_v2.Cage()
    cg.co, cg.faces, cg.piece = [np.array(p) for p in pts], [tuple(q) for q in quads.tolist()], pieces.tolist()
    eyes = {}
    # the left eye from the photo; the right one its exact mirror (the target is not symmetric)
    marks, seen, views = photo_marks(breed_id, args.cams)
    frame, radius, theta, said = eye_frame(tg, marks, seen, views, breed_id)
    fv.EYE_R, fv.EYE_THETA = radius, theta
    eyes = {"radiusMm": round(radius, 2), "openingDeg": [round(float(np.degrees(t)), 1) for t in theta], "centre": np.round(frame[0], 1).tolist(), **said}
    for side, rim in ((1, rims[0]), (-1, rims[1])):
        cut_eye(cg, rim, frame if side > 0 else tuple(v * (-1, 1, 1) for v in frame), side)
    head_ids = np.unique(quads[pieces == 1]).tolist()
    loop, lower, mouth = mouth_loop(cg, head_ids, args.lip, eyes["centre"][1])
    cut_mouth(cg, loop, lower)

    keep = [i for i, f in enumerate(cg.faces) if f is not None]
    faces = [cg.faces[i] for i in keep]
    fpiece = np.array([PIECE.get(cg.piece[i], cg.piece[i]) if isinstance(cg.piece[i], str) else cg.piece[i] for i in keep])
    co = np.array(cg.co)
    mirror = rh.mirror_by_tree(co, 0.05)
    co = rv.symmetrize(co, mirror)
    faces = oriented(faces, fpiece, co)
    obj = rh.make_object(f"{args.name}_r2", co, faces, fpiece, r1)
    for name, group in cg.groups.items():
        vg = obj.vertex_groups.new(name=name)
        for v, w in group.items():
            vg.add([int(v)], float(w), "REPLACE")
    # what the cut made or moved: every new vertex, and the moved R1 rings (in the lid and mouth groups)
    cut = np.array(sorted(set(range(len(pts), len(co))) |
                          {int(v) for g, m in cg.groups.items() if g.startswith(("lid.", "eye.", "mouth.")) for v in m}))
    report = {"k9": "retopo-face", "breed": args.name, "mouth": mouth}
    report.update(gates(obj, faces, fpiece, mirror, tg, eyes))
    if not args.no_detail:
        ears_all = np.vstack([e[0] for e in ears])
        report["detail"] = rh.add_detail(obj, tg, ring_c, ring_n, [(ears_all, *rh.DETAIL_EAR), (co[cut], *DETAIL_KEEP_OUT)])
        d = gates(obj, faces, fpiece, mirror, tg, eyes)
        report["detail"].update({k: d[k] for k in ("crossings", "eyeballSkin", "tongueSkin", "eyeballClearMm", "tongueOffCavity")})
    r1.hide_render = True
    obj["k9_r2_mouth_loop"] = json.dumps([int(x) for x in loop])
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out, compress=True)
    print(json.dumps(report))


if __name__ == "__main__":
    main()

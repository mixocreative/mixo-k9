"""PARTS V2 - step 2 of the v2 base: the ear and tail parts built ON the sockets (D-SOCKET-1). numpy only.

Job: one part = an open tube whose first ring IS its socket's ring (12 for an ear, 8 for the tail), closed at the
tip. `build_part` returns only the part's own vertices and quads; a quad corner that is a socket vertex is
written as -(slot + 1), so the same part joins any dog whose socket has those slots (the app copies the posed
ring onto it, D-PARTS-3; make_parts_v2.py merges it in Blender). An ear is the LEFT ear; the right one is
`mirror_part` of it, joined to ear.R's ring slot for slot (ear.R's slot i is the mirror of ear.L's).

How an ear is laid out:
  - the 12-vertex socket ring (a 4 x 2 patch outline: slots 0-4 down the front edge, 4-6 the bottom, 6-10 up
    the back, 10-0 the top);
  - a STEP-DOWN band to 8 (D-EAR-1's flap rings, plan "Sockets": inside the part, never on the head): each long
    side's 4 edges meet 2 through one extra vertex (4 quads), each short side passes straight (2 quads);
  - EAR_RINGS 8-vertex rings along the part's path, a 2 x 2 cap at the tip.
  The tail has no step-down: TAIL_RINGS 8-vertex rings from its 8-vertex socket, a 2 x 2 cap.
The shapes (path, width, thickness, which way the leather faces, cup) are the catalogue parts' own
(`blender/parts/part_shapes.py`, D-PARTS-1), read in mm from their root; only the way they are cut into rings
is new.
Traps:
  - A ring's slot order must keep the socket's turn. Each ring after the first takes the cyclic shift (and only
    the turn) of its section that lies closest to the ring before it; an ear may only shift by whole corners
    (2 slots), so a corner stays a corner all the way to the tip.
  - Subdivision pulls the surface inside the cage: the sections are typed at finished size and grown here
    (part_shapes.sweep's own factor), as the old parts were.
"""
import importlib.util
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_shapes = importlib.util.spec_from_file_location("part_shapes", os.path.join(HERE, "..", "parts", "part_shapes.py"))
part_shapes = importlib.util.module_from_spec(_shapes)
_shapes.loader.exec_module(part_shapes)

MM = 1000.0
EAR_RINGS = 6          # 8-vertex rings after the step-down: 12 + 8 x 5 + 4 = 56 quads an ear (spec: 59)
TAIL_RINGS = 10        # 8-vertex rings after the socket: 8 x 10 + 4 = 84 quads (spec: 84; a curl of 300 deg needs them)
OUT_MM = 6.0           # the first ring stands this far off the skin, along the socket's outward normal
# (lift up the socket's long side, out of the skin) mm where a part's path starts, per part; parts not named
# start at (0, OUT_MM). Set by make_parts_v2.py --tune (the least crossings inside the part at rest and posed).
# Parts that are not mirror-symmetric on purpose, with the reason; make_parts_v2.py reports their symmetry
# but does not fail it.
ASYMMETRIC = {"tail-curled": "the curl leans to the left so its tip lies beside the curl's root (part_shapes._curl)"}
PART_FIT = {"ear-erect": (60.0, 28.0), "ear-drop": (-30.0, 12.0), "ear-rose": (0.0, 6.0), "ear-button": (20.0, 18.0),
            "ear-pendant": (-15.0, 12.0), "tail-bob": (0.0, 12.0)}
# HUG: the flap past its fold lies ON the head (owner, quality round 2: hanging ears stood off the cheek "like
# headphones"). Per ear: (first key hugged, gap mm from the flap's inner face to the skin; < 0 sinks it in,
# the allowed overlap the export's union closes). Keys before `first` keep the catalogue path (root and fold);
# the hug eases in over one key. Needs `skin` (the subdivided base's vertices and normals): without it (the
# selftest) the part keeps the catalogue path. Trap: the hug is measured on the BASE's rest head; on a breed
# with a narrower head the app keeps the part's shape, so the flap stands off by the difference.
HUG = {"ear-drop": (4, 0.0), "ear-pendant": (4, -1.0), "ear-rose": (6, 1.0), "ear-button": (6, 1.0)}
GROW = 6 / (4 + 2 * math.cos(2 * math.pi / 8))   # an 8-ring keeps 0.90 of its radius after subdivision
# Ear rings: slot i of an 8-ring at section angle 45 deg x (i + 1), so slot 0 is the (+width, +face) corner and
# the corners are the even slots, as the socket's 12-ring has them at 0, 4, 6 and 10.
EAR_ANGLES = np.radians(45.0 * (np.arange(8) + 1))
# Tail rings: slot 0 on the top midline (the socket's start vertex), then toward +X.
TAIL_ANGLES = np.radians(90.0 - 45.0 * np.arange(8))


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def newell(points):
    p = np.asarray(points, float)
    q = np.roll(p, -1, axis=0)
    return np.array([np.sum((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])), np.sum((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])),
                     np.sum((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1]))])


def socket_frame(ring, kind):
    """(centre, n out, w, f) of a socket ring in slot order. Ear: w up its long side (bottom to top), f its
    front. Tail: w across (+X), f up its middle (start vertex side)."""
    ring = np.asarray(ring, float)
    c = ring.mean(axis=0)
    n = unit(newell(ring))                                   # counter-clockwise from outside: the right hand points out
    if kind == "ear":
        w = ring[[10, 11, 0]].mean(axis=0) - ring[[4, 5, 6]].mean(axis=0)
        f = ring[[1, 2, 3]].mean(axis=0) - ring[[7, 8, 9]].mean(axis=0)
    else:
        w = ring[2] - ring[6]
        f = ring[0] - ring[4]
    w = unit(w - n * (w @ n))
    f = unit(f - n * (f @ n) - w * (f @ w))
    return c, n, w, f


def section(centre, w, f, a, b, under, cup, shape, angles):
    """8 points round `centre`: half width a along w, b toward f, `under` away from it; shape 2 is an ellipse,
    6 a rounded slab (part_shapes.sweep's section, with its cup)."""
    cs, sn = np.cos(angles), np.sin(angles)
    x = a * np.sign(cs) * np.abs(cs) ** (2 / shape)
    z = np.where(sn >= 0, b, under) * np.sign(sn) * np.abs(sn) ** (2 / shape)
    z = z + cup * x * x / a
    return centre + np.outer(x, w) + np.outer(z, f)


def match(ring, before, shifts):
    """`ring` re-ordered to follow `before`: the same turn about their common axis, then the allowed cyclic
    shift that puts each slot nearest the one before it."""
    axis = unit(ring.mean(axis=0) - before.mean(axis=0))
    if newell(ring) @ axis * (newell(before) @ axis) < 0:
        ring = ring[[0] + list(range(len(ring) - 1, 0, -1))]
    a, b = ring - ring.mean(axis=0), before - before.mean(axis=0)
    a /= np.linalg.norm(a, axis=1).mean()
    b /= np.linalg.norm(b, axis=1).mean()
    return np.roll(ring, -min(shifts, key=lambda s: np.sum((np.roll(a, -s, axis=0) - b) ** 2)), axis=0)


def path_frames(keys, start, length_mm):
    """Stations along a catalogue part's keys (from its root, key 1; key 0 is the old collar, dropped):
    (centre, w, f, a, b, under, cup) per station, the path moved to start at `start` and stretched to
    `length_mm` if given."""
    keys = np.asarray(keys, float)[1:]
    pos = (keys[:, :3] - keys[0, :3]) * MM
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pos, axis=0), axis=1))])
    if length_mm:
        pos *= length_mm / arc[-1]
        arc *= length_mm / arc[-1]
    return pos + start, arc, keys


def ring_stations(keys, start, count, length_mm, first_at=0.12, hug=None, skin=None):
    """`count` stations spread along the path from `first_at` of its length to the tip, each
    (centre, tangent, a, b, under, face, cup) in mm. hug (share per key, gap mm) with skin (points, normals):
    each station is moved by its share toward the skin, its inner face `gap` off it and facing it."""
    pos, arc, keys = path_frames(keys, start, length_mm)
    s = np.linspace(first_at, 1.0, count) * arc[-1]
    rows = np.column_stack([np.interp(s, arc, pos[:, i]) for i in range(3)] + [np.interp(s, arc, keys[:, i]) for i in range(3, keys.shape[1])])
    centres, faces = rows[:, :3].copy(), [unit(r[6:9]) for r in rows]
    if hug is not None and skin is not None:
        share = np.interp(s, arc, hug[0][1:])                  # keys[0], the collar, is dropped by path_frames
        for k, (r, sh) in enumerate(zip(rows, share)):
            if sh > 0:
                near, normal = nearest_skin(centres[k], skin)
                centres[k] += sh * (near + normal * (r[4] * MM + hug[1]) - centres[k])
                faces[k] = unit(faces[k] + sh * (-normal - faces[k]))
    tangent = np.gradient(centres, axis=0)
    return [(c, unit(t), r[3] * MM * GROW, r[4] * MM * GROW, r[5] * MM * GROW, fc, r[9])
            for c, t, r, fc in zip(centres, tangent, rows, faces)]


def nearest_skin(point, skin):
    """(nearest skin point, its unit normal) of `point`; skin = (points (n,3), normals (n,3)) of a dense mesh
    (the subdivided base: vertices 2-5 mm apart, so the nearest vertex is the nearest surface to that)."""
    points, normals = skin
    i = int(np.argmin(np.sum((points - point) ** 2, axis=1)))
    return points[i], unit(normals[i])


def ring_at(station, before, shape, angles, shifts):
    centre, t, a, b, under, face, cup = station
    w = unit(np.cross(t, face))
    f = unit(np.cross(w, t))
    return match(section(centre, w, f, a, b, under, cup, shape, angles), before, shifts)


def step_down(outer, inner, extra):
    """Quads from a 12-ring (outer slots) to an 8-ring (inner ids), `extra` the two long sides' middle
    vertices. Long side o0..o4 -> i0..i2 through m: (o0,o1,m,i0) (o1,o2,o3,m) (m,o3,o4,i2) (i0,m,i2,i1)."""
    quads = []
    for (o, i, m) in (((0, 1, 2, 3, 4), (0, 1, 2), extra[0]), ((6, 7, 8, 9, 10), (4, 5, 6), extra[1])):
        o0, o1, o2, o3, o4 = (outer[x] for x in o)
        i0, i1, i2 = (inner[x] for x in i)
        quads += [(o0, o1, m, i0), (o1, o2, o3, m), (m, o3, o4, i2), (i0, m, i2, i1)]
    for (o, i) in (((4, 5, 6), (2, 3, 4)), ((10, 11, 0), (6, 7, 0))):
        quads += [(outer[o[0]], outer[o[1]], inner[i[1]], inner[i[0]]), (outer[o[1]], outer[o[2]], inner[i[2]], inner[i[1]])]
    return quads


def tube(rings):
    """Quads between consecutive rings of ids (same length), each turning the same way as its ring."""
    out = []
    for r0, r1 in zip(rings, rings[1:]):
        k = len(r0)
        out += [(r0[i], r0[(i + 1) % k], r1[(i + 1) % k], r1[i]) for i in range(k)]
    return out


def cap(ring, verts, bulge):
    """A 2 x 2 grid over an 8-ring (corners at its even slots), its middle vertex pushed out by `bulge`."""
    mid = len(verts)
    verts.append(np.mean([verts[i] for i in ring], axis=0) + bulge)
    r = ring
    return [(r[0], r[1], mid, r[7]), (r[1], r[2], r[3], mid), (mid, r[3], r[4], r[5]), (r[7], mid, r[5], r[6])]


def build_part(part_id, socket_ring, fit=None, skin=None, hug=None):
    """{verts (m,3) mm, quads (ids >= 0 the part's, < 0 socket slot -(s+1)), t (m,) 0 root .. 1 tip by arc,
    path (k,3) the ring centres root to tip (where make_parts_v2 lays the chain's bones)}.
    fit (lift, out): where the part's path starts, mm up the socket's long side and out of the skin (PART_FIT).
    skin (points, normals) of the subdivided base at rest: a hanging or folded ear's flap is laid on it (HUG;
    `hug` = (first key, gap mm) overrides it, for make_parts_v2.py --tune). Without skin the catalogue path."""
    spec = part_shapes.PARTS[part_id]
    kind = spec["kind"]
    ring = np.asarray(socket_ring, float)
    c, n, w, f = socket_frame(ring, kind)
    lift, out = fit or PART_FIT.get(part_id, (0.0, OUT_MM))
    start = c + n * out + w * lift
    sock = [-(s + 1) for s in range(len(ring))]
    verts = []

    def add(points):
        ids = list(range(len(verts), len(verts) + len(points)))
        verts.extend(np.asarray(points, float))
        return ids
    if kind == "ear":
        keys = np.array(spec["keys"], float)
        first, gap = hug or HUG.get(part_id, (len(keys), 0.0))
        share = np.clip(np.arange(len(keys)) - first + 1, 0, 1)      # 0 before `first`, 1 from it on
        prev = ring[[0, 2, 4, 5, 6, 8, 10, 11]]         # the socket's corners and long-side middles
        ids = []
        stations = ring_stations(keys, start, EAR_RINGS, None, first_at=0.0, hug=(share, gap), skin=skin)
        for st in stations:
            prev = ring_at(st, prev, 6.0, EAR_ANGLES, (0, 2, 4, 6))
            ids.append(add(prev))
        first = np.array([verts[i] for i in ids[0]])
        mids = add([(ring[2] + first[1]) / 2, (ring[8] + first[5]) / 2])
        quads = step_down(sock, ids[0], mids)
    else:
        stations = ring_stations(spec["keys"], start, TAIL_RINGS, None, first_at=0.0)
        prev, ids = ring, [sock]
        for st in stations:
            prev = ring_at(st, prev, spec.get("n", 2.0), TAIL_ANGLES, range(8))
            ids.append(add(prev))
        quads = []
    quads += tube(ids)
    tip = stations[-1]
    quads += cap(ids[-1], verts, tip[1] * min(tip[2], tip[3]) * 0.6)
    path = np.array([st[0] for st in stations] + [verts[-1]])
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    arc /= arc[-1]
    t = np.zeros(len(verts))
    for k, r in enumerate(x for x in ids if x[0] >= 0):
        t[r] = arc[k]
    t[-1] = 1.0
    return dict(kind=kind, verts=np.array(verts), quads=quads, t=t, path=path)


def along(path, fractions):
    """Points at the given shares of a polyline's length."""
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    return np.array([[np.interp(x * arc[-1], arc, path[:, i]) for i in range(3)] for x in fractions])


def mirror_part(part):
    """The right-hand copy: x negated, every quad's turn reversed (slot ids unchanged: ear.R's slot i mirrors ear.L's)."""
    return dict(part, verts=part["verts"] * [-1, 1, 1], quads=[q[::-1] for q in part["quads"]])


def joined(body_co, body_faces, drop_faces, parts):
    """The body with the named faces removed and each (part, socket ids by slot) merged on: (co, faces, piece
    per face: 'body' or the part's name, kept: old body vertex -> new id). Vertices no face uses any more (the
    removed patches' inner ones) are dropped."""
    co = [np.asarray(body_co, float)]
    faces = [f for i, f in enumerate(body_faces) if i not in drop_faces]
    piece = ["body"] * len(faces)
    base = len(body_co)
    for name, part, ids in parts:
        for q in part["quads"]:
            faces.append([ids[-x - 1] if x < 0 else base + x for x in q])
            piece.append(name)
        co.append(part["verts"])
        base += len(part["verts"])
    co = np.vstack(co)
    used = sorted({x for f in faces for x in f})
    new = {old: i for i, old in enumerate(used)}
    return co[used], [[new[x] for x in f] for f in faces], piece, {old: new[old] for old in range(len(body_co)) if old in new}


def selftest():
    """Every part on a stand-in socket: all quads, the right size, closed once joined to a stand-in patch."""
    import json
    spec = json.load(open(os.path.join(HERE, "spec.json"), encoding="utf-8"))
    summary = json.load(open(os.path.join(HERE, "base_v2.summary.json"), encoding="utf-8"))
    rows = spec["budget"]["rows"]
    for pid, p in part_shapes.PARTS.items():
        name = "ear.L" if p["kind"] == "ear" else "tail"
        ring = np.array(summary["sockets"][name]["ring"])
        part = build_part(pid, ring)
        k = len(ring)
        assert all(len(q) == 4 for q in part["quads"]), pid
        limit = rows["ear-parts"] // 2 if p["kind"] == "ear" else rows["tail-part"]
        assert len(part["quads"]) <= limit, f"{pid}: {len(part['quads'])} quads over {limit}"
        ids = [-(s + 1) for s in range(k)]
        assert not _open_rim(part["quads"], ids), f"{pid}: the part's open rim is not its socket ring, turned as the patch was"
        assert np.isfinite(part["verts"]).all(), pid
        mirrored = mirror_part(part)
        assert np.allclose(mirrored["verts"][:, 0], -part["verts"][:, 0])
        print(f"{pid:12s} {len(part['quads']):3d} quads, {len(part['verts']):3d} verts")
    hug_check()
    print(json.dumps({"parts_v2": "selftest PASS"}))


def hug_check():
    """A hugged station lands its inner face `gap` off a flat skin (the plane x = 0, normals +x), facing it."""
    yy, zz = np.meshgrid(np.linspace(-300, 300, 121), np.linspace(-300, 300, 121))
    plane = np.column_stack([np.zeros(yy.size), yy.ravel(), zz.ravel()])
    skin = (plane, np.tile([1.0, 0, 0], (len(plane), 1)))
    keys = np.array(part_shapes.PARTS["ear-drop"]["keys"], float)
    share = np.clip(np.arange(len(keys)) - 3, 0, 1)                 # hugged from key 4 on
    for gap in (-1.0, 2.0):
        st = ring_stations(keys, np.array([40.0, 0, 0]), 8, None, first_at=0.0, hug=(share, gap), skin=skin)
        last = st[-1]
        b = last[3] / GROW                                           # the station's typed half thickness, mm
        assert abs(last[0][0] - (b + gap)) < 2.0, (gap, last[0], b)  # within one plane step of nearest vertex
        assert last[5] @ [-1, 0, 0] > 0.99, last[5]


def _open_rim(faces, ring_ids):
    """True unless the edges used once are exactly the socket ring's, each turned in ring order, as the patch
    they replace turned them (so the body round the hole, turned the other way, closes them)."""
    seen = {}
    for f in faces:
        for a, b in zip(f, list(f[1:]) + [f[0]]):
            seen[(a, b)] = seen.get((a, b), 0) + 1
    once = {e for e, k in seen.items() if k == 1 and (e[1], e[0]) not in seen}
    k = len(ring_ids)
    want = {(ring_ids[i], ring_ids[(i + 1) % k]) for i in range(k)}
    return once != want


if __name__ == "__main__":
    selftest()

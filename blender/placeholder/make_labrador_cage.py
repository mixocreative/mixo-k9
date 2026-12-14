"""
MAKE LABRADOR CAGE - seeds the draft Labrador as a LOW-POLY, ALL-QUAD cage that a person edits by
hand, with a live Subdivision Surface on it. The cage is what you edit; the smooth result prints.

THE EDITED dogs.blend IS THE SOURCE OF TRUTH. This script only CREATES the cage when the file has
none; it never rebuilds over hand edits unless told to with --force. Export is the K9 panel's
(blender/k9_panel.py: the Export button or --export) and reads the cage as it is in dogs.blend.

Commands (B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/placeholder/make_labrador_cage.py --):
  B --seed [--force]        build the cage, rig, weights, fit morphs, regions; save dogs.blend.
                            Refuses if dogs.blend exists (--force: rebuild, hand edits are LOST).
  B --look C:/some/folder   build in memory and render only (the shape-tuning loop; nothing saved).
                            Add --shrinkwrap ref.glb to try a reference on the fresh cage, unsaved.
  B --shrinkwrap ref.glb    ONE-OFF: open dogs.blend, project the cage onto a reference surface
                            (nose -Y, Z up, metres), keep every loop, save (a dated backup first).
                            The reference stays in the file in the hidden collection "Reference";
                            <ref folder>/compare/labrador/ gets reference | cage | dog pictures.
  B --detail [--force]      the DETAIL LAYER: swap the Subdivision for a Multires modifier of the same
                            levels and set its top level onto the reference --shrinkwrap left in the file (add_detail).
                            The cage is not changed. Refuses if a Multires is there (sculpting) without --force.
  (any command) --blend F   work on another .blend instead of dogs.blend (try things on a copy).
  B --renders               open dogs.blend as it is; write renders/ (smooth and cage wireframe).
  B --verify                re-import k9_out/labrador/detail.glb in a fresh Blender and check it.

How the cage is made (read build_cage): a trunk tube of 24-vertex rings from rump to nose, closed
by a 6x6 grid at each end; every other form GROWS out of a hole cut in that tube - legs (12 round),
tail, ears, eye sockets, nose pad, nostrils, toes - so each has an edge loop at its base and the
only poles are the four corners of each hole. Both sides are built by the same code mirrored in X.

Symmetry: the cage is ONE closed mesh, not a half with a Mirror modifier. Why: the panel's Check
reads the stored mesh and a half is an open mesh (not watertight), and left/right weights need both
sides. Edit with X mirror on (it is saved on in the mesh: Edit Mode > Tool > Options > Mirror X).
Modifier order: Subdivision (2/2), then Armature last. After --detail (and on every breed made by
make_breed.py) a Multires modifier, 2 levels, stands in the Subdivision's place: the same smooth
surface plus the reference's detail, which a person may sculpt. The cage is still the base mesh.

Same frame as the panel: metres, Z up, nose to -Y, left = +X, paws on Z = 0.
"""

import importlib.util
import json
import math
import os
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ph = load("make_placeholder_labrador", os.path.join(HERE, "make_placeholder_labrador.py"))   # rig fit, skin, morphs, studio
k9, anatomy = ph.k9, ph.anatomy
landmarks = load("breed_landmarks", os.path.join(os.path.dirname(HERE), "breed_landmarks.py"))   # nose, stop, skull ... and the warp

N = 24                 # vertices round the trunk; index 0 is the top centre line, 12 the bottom
LEG_N = 12             # round a leg; index 0 is dead front, turning outward
SUBDIV = 2
FIT_REACH = 0.33       # fit_surface: how far a cage vertex may move, as a share of its shortest edge
X, Y, Z = np.eye(3)
TAIL_OWN, EAR_OWN, EYE_DARK, EYE_RIM, NOSE_DARK, LIP, TOE = 1, 2, 3, 4, 5, 6, 7   # vertex tags the regions and colours read

# Trunk rings, rump to nose: (y of the ring's top, y of its bottom). Equal = an upright ring; the
# neck rings lean so they fan from the withers round to the forechest instead of shearing.
STATIONS = [(.302, .302), (.272, .272), (.223, .223), (.174, .174), (.125, .125), (.076, .076),   # 0-5: hind leg grows from 1..5
            (.034, .034), (-.007, -.007), (-.048, -.048), (-.089, -.089),
            (-.130, -.130), (-.161, -.161), (-.192, -.192), (-.215, -.225), (-.238, -.262),       # 10-14: front leg grows from 10..14
            (-.262, -.292), (-.283, -.314), (-.302, -.330), (-.321, -.344),                       # neck
            (-.342, -.362), (-.368, -.385), (-.395, -.405), (-.420, -.425),                       # 19 occiput; ear grows from 18..21
            (-.438, -.441), (-.452, -.455), (-.468, -.469),                                       # 23 brow, 24 eye, 25 stop / mouth corner
            (-.494, -.494), (-.519, -.519), (-.544, -.544), (-.566, -.566)]                       # muzzle; the last is the rim of the nose grid
HIND_K, FRONT_K, EAR_K, EYE_K, MOUTH_K = (1, 5), (10, 14), (18, 21), 24, 25
LIP_J = 8              # the trunk line that is the lip line along the muzzle (and row 5 of the nose grid)
# Heights where a leg has a ring, top down (the first is the tilted rim on the trunk). Three rings
# at each joint: elbow .30, wrist .11; stifle .295, hock .13.
FRONT_Z = [.296, .270, .250, .232, .208, .182, .156, .132, .115, .100, .082, .062]
HIND_Z = [.330, .300, .278, .258, .246, .222, .196, .170, .146, .128, .112, .092, .070]
# Per-ring changes to the silhouette the anatomy table gives: {ring: {column: value}}.
# Columns: zt top, zb bottom, w half width, wide (height of the widest point 0..1), nt, nb (squareness).
TUNE = {0: dict(zt=.527, zb=.405, w=.092, nt=2.4), 1: dict(zt=.534, zb=.338, w=.108),
        19: dict(w=.080), 20: dict(w=.086), 21: dict(w=.088), 22: dict(w=.084), 23: dict(w=.077), 24: dict(w=.064), 25: dict(w=.054)}   # a full rump for the tail and the grid behind


def S(v, n=2.2):
    return np.sign(v) * np.abs(v) ** (2.0 / n)


def mir(points, side):
    return np.asarray(points, float) * [side, 1, 1]


# ----------------------------------------------------------------------------------------
# Where the vertices go: the anatomy tables, sampled at the cage's own rings.
# ----------------------------------------------------------------------------------------
def trunk_rows():
    table = np.array(sorted(anatomy.BODY))
    at = lambda y, col: float(np.interp(y, table[:, 0], table[:, col]))
    rows = []
    for k, (yt, yb) in enumerate(STATIONS):
        wide = at((yt + yb) / 2, 4)
        ym = yb + (yt - yb) * wide
        row = dict(yt=yt, yb=yb, zt=at(yt, 1), zb=at(yb, 2), w=at(ym, 3), wide=wide, nt=at(ym, 5), nb=at(ym, 6))
        row.update(TUNE.get(k, {}))
        rows.append(row)
    return rows


def trunk_point(row, j):
    """Vertex j of a trunk ring: 15 degrees apart from the top centre, down the left side first."""
    t = math.radians(15 * j)
    s, c = math.sin(t), math.cos(t)
    e = 2.0 / (row["nt"] if c >= 0 else row["nb"])
    v = math.copysign(abs(c) ** e, c)                       # 1 top .. -1 bottom
    ym, zm = (row[b] + (row[t_] - row[b]) * row["wide"] for t_, b in (("yt", "yb"), ("zt", "zb")))
    far_y, far_z = (row["yt"], row["zt"]) if v >= 0 else (row["yb"], row["zb"])
    return np.array([row["w"] * math.copysign(abs(s) ** e, s), ym + (far_y - ym) * abs(v), zm + (far_z - zm) * abs(v)])


def leg_section(table, z):
    rows = np.array(table)[::-1]                            # ascending z
    yf, yb, xi, xo = (np.interp(z, rows[:, 0], rows[:, i]) for i in (1, 2, 3, 4))
    return (xi + xo) / 2, (yf + yb) / 2, (xo - xi) / 2, (yb - yf) / 2


def leg_mass_x(table, y, z):
    """Outer x of the shoulder or thigh at a point of the trunk's side, 0 where the leg is not."""
    rows = np.array(table)
    if not rows[:, 0].min() <= z <= rows[:, 0].max():
        return 0.0
    cx, cy, rx, ry = leg_section(table, z)
    u = abs((y - cy) / ry)
    return 0.0 if u >= 1 else cx + rx * (1 - u ** 2.2) ** (1 / 2.2)


def leg_ring(table, z, lean_x=0.0, lean_y=None, square=1.0):
    """A leg's section at height z, LEG_N points from dead front turning outward (left leg).
    The ring leans to stay square to the bone where the leg slopes (the shin), and by lean_x
    sideways (the rim on the trunk is higher outside than inside)."""
    phi = np.arange(LEG_N) * 2 * np.pi / LEG_N
    cy_at = lambda h: leg_section(table, h)[1]
    if lean_y is None:
        lean_y = square * float(np.clip(-0.8 * (cy_at(z + .02) - cy_at(z - .02)) / .04, -0.7, 0.7))
    cx0, cy0, _, _ = leg_section(table, z)
    zi = np.full(LEG_N, z)
    for _ in range(5):                                      # each point reads the table at its own height
        cx, cy, rx, ry = leg_section(table, zi)
        x, y = cx + rx * S(np.sin(phi)), cy - ry * S(np.cos(phi))
        zi = z + lean_y * (y - cy0) + lean_x * (x - cx0)
    return np.column_stack([x, y, zi])


def paw_rings(table):
    """Top and sole edge of the paw: a round puck wider and longer than the pastern above it."""
    cx, cy, _, ry = leg_section(table, .04)
    phi = np.arange(LEG_N) * 2 * np.pi / LEG_N
    ring = lambda rx, ry_, z, dy: np.column_stack([cx + rx * S(np.sin(phi), 2.6), cy - .010 + dy - ry_ * S(np.cos(phi), 2.6), np.full(LEG_N, z)])
    return ring(.034, ry + .008, .040, 0), ring(.036, ry + .011, .003, -.002)


EAR_NORMALS = [(-.6, 0, .8), (0, 0, 1), (.75, 0, .66), (1, 0, .1), (1, 0, 0), (1, 0, -.1)]


def ear_rings():
    """(centre, sheet normal, half thickness, half width) from the rim on the skull to the tip. The
    normal turns from 'up the skull' to 'outward' as the leather folds over and hangs."""
    rings = [(np.array(p), np.array(n, float), t, w) for (p, w), n, t in zip(anatomy.EAR, EAR_NORMALS, anatomy.EAR_THICK)]
    base = tuple(a + (b - a) * .35 for a, b in zip(rings[0], rings[1]))   # a second loop round the ear's base
    return rings[:1] + [base] + rings[1:]


def ear_ring(centre, normal, thick, wide):
    """8 points: the outer sheet front to back, then the inner sheet back to front."""
    p, n = np.array(centre, float), np.array(normal, float) / np.linalg.norm(normal)
    across = [(-1, .6), (-1 / 3, 1), (1 / 3, 1), (1, .6)]   # (along the width, share of the thickness): thin edges
    outer = [p + n * thick * t + Y * wide * a for a, t in across]
    inner = [p - n * thick * t + Y * wide * a for a, t in reversed(across)]
    return np.array(outer + inner)


def eye_ring(centre, normal, ra, rb, depth, count=8):
    """An almond round the eye: `ra` along the corners' axis, `rb` across it, `depth` out of the skin."""
    n = np.array(normal, float)
    a = np.array(anatomy.EYE_AXIS, float)
    a = a - n * (a @ n)
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    b = b if b[2] > 0 else -b
    t = np.arange(count) * 2 * np.pi / count
    return centre + np.outer(ra * S(np.cos(t), 1.7), a) + np.outer(rb * S(np.sin(t), 1.7), b) + n * depth


def tail_stations(count=10):
    """(centre, radius) along the otter tail, from where it leaves the rump to just short of the tip."""
    pts, radii = np.array([p for p, _ in anatomy.TAIL]), np.array([r for _, r in anatomy.TAIL])
    s = anatomy.arc_length(pts)
    at = np.concatenate([[s[0] + .046, s[0] + .058], np.linspace(s[0] + .08, s[-1] - .012, count - 2)])
    return [(np.array([np.interp(a, s, pts[:, i]) for i in range(3)]), float(np.interp(a, s, radii))) for a in at]


# ----------------------------------------------------------------------------------------
# Topology tools: every form is a hole in the surface, rings grown from its rim, a grid cap.
# ----------------------------------------------------------------------------------------
def open_hole(bm, faces, u, v):
    """Delete `faces`; return the hole's rim in edge order: starting at the vertex furthest along
    `u` from the rim's middle, walking toward `v`. Mirror u and v to get the mirrored order."""
    verts = {vert for f in faces for vert in f.verts}
    bmesh.ops.delete(bm, geom=list(faces), context="FACES")
    rim = {vert for vert in verts if vert.is_valid}
    u, v = Vector(u), Vector(v)
    middle = sum((vert.co for vert in rim), Vector()) / len(rim)
    start = max(rim, key=lambda vert: (vert.co - middle).normalized().dot(u))
    beside = lambda vert: [e.other_vert(vert) for e in vert.link_edges if e.is_boundary and e.other_vert(vert) in rim]
    order = [start, max(beside(start), key=lambda vert: (vert.co - start.co).dot(v))]
    while len(order) < len(rim):
        order.append(next(vert for vert in beside(order[-1]) if vert is not order[-2]))
    return order


def place(ring, points):
    for vert, p in zip(ring, points):
        vert.co = p


def grow(bm, ring, points, tag=None, value=0):
    """A new ring at `points`, joined to `ring` by quads. Returns (new ring, the quads)."""
    new = [bm.verts.new(p) for p in points]
    if tag:
        for vert in new:
            vert[tag] = value
    n = len(ring)
    return new, [bm.faces.new((ring[i], ring[(i + 1) % n], new[(i + 1) % n], new[i])) for i in range(n)]


def cap_grid(bm, ring, a, b, corner=0, bulge=(0, 0, 0), tag=None, value=0):
    """Close a ring of 2(a+b) vertices with an a x b grid of quads. ring[corner] is a grid corner;
    the next `a` edges are the first row. Returns (vertex grid [row][col], face grid)."""
    n = len(ring)
    assert n == 2 * (a + b), (n, a, b)
    at = lambda i: ring[(corner + i) % n]
    grid = [[None] * (a + 1) for _ in range(b + 1)]
    for c in range(a + 1):
        grid[0][c], grid[b][a - c] = at(c), at(a + b + c)
    for r in range(b + 1):
        grid[r][a], grid[b - r][0] = at(a + r), at(2 * a + b + r)
    co = lambda vert: np.array(vert.co)
    for r in range(1, b):
        for c in range(1, a):
            s, t = c / a, r / b                              # a Coons patch of the rim, domed by `bulge`
            p = ((1 - t) * co(grid[0][c]) + t * co(grid[b][c]) + (1 - s) * co(grid[r][0]) + s * co(grid[r][a])
                 - (1 - s) * (1 - t) * co(grid[0][0]) - s * (1 - t) * co(grid[0][a]) - (1 - s) * t * co(grid[b][0]) - s * t * co(grid[b][a]))
            grid[r][c] = bm.verts.new(p + np.array(bulge, float) * math.sqrt(16 * s * (1 - s) * t * (1 - t)))
            if tag:
                grid[r][c][tag] = value
    faces = [[bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c])) for c in range(a)] for r in range(b)]
    return grid, faces


# ----------------------------------------------------------------------------------------
# The cage.
# ----------------------------------------------------------------------------------------
def trunk_points():
    rows = trunk_rows()
    P = np.array([[trunk_point(row, j) for j in range(N)] for row in rows])
    lip = lambda y: float(anatomy.lip_z(y))
    for k in range(len(rows)):
        for j in range(1, N // 2):
            p = P[k, j]
            for table in (anatomy.FRONT_LEG, anatomy.HIND_LEG):   # the shoulder and thigh lie on the trunk's side
                if j <= 8 and p[0] > leg_section(table, p[2])[0] - .02:
                    p[0] = max(p[0], leg_mass_x(table, p[1], p[2]))
            if k >= MOUTH_K:                                 # the mouth: flews over the lip line, a narrower jaw under it
                if j == LIP_J:
                    p[:] = (p[0] - .006, p[1], lip(p[1]))
                elif j == LIP_J - 1:
                    p[:] = (p[0] + .003, p[1], lip(p[1]) + .007)
                elif j == LIP_J - 2:
                    p[2] = lip(p[1]) + .024
                elif j > LIP_J:
                    p[0] *= .84
            P[k, N - j] = p * [-1, 1, 1]
    return P


def build_cage():
    """The whole cage as a bmesh, with a vertex int layer 'k9_tag'. Returns (bm, eyeball centre)."""
    bm = bmesh.new()
    tag = bm.verts.layers.int.new("k9_tag")
    P = trunk_points()
    K = len(P)
    V = [[bm.verts.new(P[k, j]) for j in range(N)] for k in range(K)]
    F = [[bm.faces.new((V[k][j], V[k][(j + 1) % N], V[k + 1][(j + 1) % N], V[k + 1][j])) for j in range(N)] for k in range(K - 1)]
    face = lambda k, j, side: F[k][j] if side > 0 else F[k][N - 1 - j]
    # Both end grids: the top row is trunk verts -3..3, so the back's centre lines run onto the tail and the nose.
    rump, rump_faces = cap_grid(bm, V[0], 6, 6, corner=N - 3, bulge=(0, .013, 0))
    nose, nose_faces = cap_grid(bm, V[-1], 6, 6, corner=N - 3, bulge=(0, -.010, 0))
    for vert in [V[k][j] for k in range(MOUTH_K, K) for j in (LIP_J, N - LIP_J)] + nose[5]:
        vert[tag] = LIP
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # -- tail: out of the top of the rump grid
    stations = tail_stations()
    circle = lambda c, r, tilt=0.0: np.array([c + r * (math.cos(a) * (Z - Y * tilt) + math.sin(a) * X) for a in np.arange(8) * math.pi / 4])
    ring = open_hole(bm, [rump_faces[r][c] for r in (0, 1) for c in (2, 3)], Z, X)
    place(ring, circle(stations[0][0], stations[0][1], tilt=.25))
    for vert in ring:
        vert[tag] = TAIL_OWN
    for centre, radius in stations[1:]:
        ring, _ = grow(bm, ring, circle(centre, radius), tag, TAIL_OWN)
    cap_grid(bm, ring, 2, 2, corner=7, bulge=(0, .012, -.002), tag=tag, value=TAIL_OWN)

    # -- nose pad and nostrils: out of the top of the nose grid (4 wide, 3 tall)
    pad_at = np.array(anatomy.NOSE) + (0, .002, 0)
    turn = np.radians([0, 20, 42, 72, 108, 138, 160, 180])
    turn = np.concatenate([turn, 2 * np.pi - turn[-2:0:-1]])
    pad = lambda rx, rz, y: np.column_stack([rx * S(np.sin(turn), 3), np.full(14, y), pad_at[2] + rz * S(np.cos(turn), 3)])
    ring = open_hole(bm, [nose_faces[r][c] for r in (0, 1, 2) for c in (1, 2, 3, 4)], Z, X)
    place(ring, pad(.0235, .0165, pad_at[1]))
    ring, _ = grow(bm, ring, pad(.0225, .0155, pad_at[1] - .004), tag, NOSE_DARK)
    grid, pad_faces = cap_grid(bm, ring, 4, 3, corner=12, bulge=(0, -.004, 0), tag=tag, value=NOSE_DARK)
    for side, col in ((1, 3), (-1, 0)):                      # a nostril in the lower outer corner of each half
        f = pad_faces[1][col]
        centre = np.array(f.calc_center_median())
        ring = open_hole(bm, [f], Z, X * side)
        rim = np.array([v.co for v in ring])
        for scale, deep in ((.7, .005), (.45, .011)):
            ring, _ = grow(bm, ring, centre + (rim - centre) * scale + Y * deep, tag, NOSE_DARK)
        bm.faces.new(ring)

    eyeball = None
    for side in (1, -1):
        # -- legs
        for table, (ka, kb), heights in ((anatomy.FRONT_LEG, FRONT_K, FRONT_Z), (anatomy.HIND_LEG, HIND_K, HIND_Z)):
            # the rim on the trunk: higher outside than inside; the thigh's also higher behind than at the flank
            lean = np.array((.7, 0.0) if table is anatomy.FRONT_LEG else (.45, .22))
            top = leg_ring(table, heights[0], *lean)
            top[:, 1] = np.clip(top[:, 1], STATIONS[kb][1] - .01, STATIONS[ka][1] + .012)   # the rim stays inside its own rings
            ring = open_hole(bm, [face(k, j, side) for k in range(ka, kb) for j in (9, 10)], -Y, X * side)
            place(ring, mir(top, side))
            # Trap: the next two rings ease out of the rim's lean. Level rings straight under a leaning
            # rim cross it, and the smooth surface then passes through itself (not Printable, D-LABEL-1).
            for z, ease in zip(heights[1:3], (.6, .25)):
                ring, _ = grow(bm, ring, mir(leg_ring(table, z, *(lean * ease)), side))
            for i, z in enumerate(heights[3:]):                # ...and turn square to the bone over the next three
                ring, _ = grow(bm, ring, mir(leg_ring(table, z, square=min(1, (i + 1) / 4)), side))
            paw_top, paw_sole = paw_rings(table)
            ring, _ = grow(bm, ring, mir(paw_top, side))
            ring, band = grow(bm, ring, mir(paw_sole, side))
            sole = np.array([v.co for v in ring])
            inner, _ = grow(bm, ring, sole.mean(axis=0) + (sole - sole.mean(axis=0)) * .6 - Z * .003)
            cap_grid(bm, inner, 4, 2, corner=LEG_N - 2)
            for i, (splay, reach) in zip((LEG_N - 2, LEG_N - 1, 0, 1), ((-.4, .013), (-.1, .018), (.1, .018), (.4, .013))):
                add_toe(bm, band[i], Vector((splay * side, -1, 0)).normalized(), reach, tag)   # two long middle toes, two shorter outer

        # -- ear: a flap of two sheets out of three faces on the corner of the skull
        rings = [mir(ear_ring(*r), side) for r in ear_rings()]
        ring = open_hole(bm, [face(k, 3, side) for k in range(*EAR_K)], mir((-.35, -.8, .5), side), mir((-.6, 0, .8), side))
        place(ring, rings[0])
        for points in rings[1:]:
            ring, _ = grow(bm, ring, points, tag, EAR_OWN)
        cap_grid(bm, ring, 3, 1, tag=tag, value=EAR_OWN)

        # -- eye: orbit rim, lid margin, inside of the lid, then the ball, all one skin (one solid)
        faces = [face(k, j, side) for k in (EYE_K - 1, EYE_K) for j in (2, 3)]
        normal = np.sum([f.normal for f in faces], axis=0)
        normal /= np.linalg.norm(normal)
        at, normal = mir(anatomy.EYE, side), normal
        axis = mir(anatomy.EYE_AXIS, side)
        ring_at = lambda ra, rb, depth: mir(eye_ring(mir(at, side), mir(normal, side), ra, rb, depth), side)
        ring = open_hole(bm, faces, axis, Z)
        place(ring, ring_at(.0215, .0145, .0005))
        for ra, rb, depth, value in ((.0182, .0112, .0012, 0), (.0150, .0082, .0012, EYE_RIM), (.0138, .0070, -.0022, EYE_DARK), (.0126, .0062, -.0034, EYE_DARK)):
            ring, _ = grow(bm, ring, ring_at(ra, rb, depth), tag, value)
        cap_grid(bm, ring, 2, 2, corner=1, bulge=normal * .004, tag=tag, value=EYE_DARK)
        if side > 0:
            eyeball = at - normal * (anatomy.EYE_R + .0015)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    assert all(len(f.verts) == 4 for f in bm.faces), "the cage must be all quads"
    bad = [e for e in bm.edges if not e.is_manifold]
    assert not bad, f"the cage must be closed: {len(bad)} open edges, first at {[tuple(round(c, 3) for c in v.co) for v in bad[0].verts]}, boundary={sum(e.is_boundary for e in bad)}, {sorted({tuple(round(c, 2) for c in ((e.verts[0].co+e.verts[1].co)/2)) for e in bad})[:40]}"
    return bm, eyeball


def add_toe(bm, face, forward, reach, tag):
    """A toe out of one face of the paw's front: a knuckle ring, a lower, smaller tip ring, a cap."""
    centre = np.array(face.calc_center_median())
    ring = open_hole(bm, [face], forward.cross(Vector(Z)), Z)
    rim = np.array([v.co for v in ring])
    f = np.array(forward)
    ring, _ = grow(bm, ring, centre + (rim - centre) * [.97, .97, .96] + f * reach * .25 + Z * .001, tag, TOE)
    ring, _ = grow(bm, ring, centre + (rim - centre) * [.95, .95, .92] + f * reach * .6 + Z * .002, tag, TOE)
    ring, _ = grow(bm, ring, centre + (rim - centre) * [.75, .75, .5] + f * reach - Z * .008, tag, TOE)
    bm.faces.new(ring)


def fit_surface(body, rounds=4):
    """Move the cage so the SUBDIVIDED surface passes through where the cage was put. A subdivision
    surface lies inside its cage (thin toes, ears and the tail tip shrink most); this undoes that,
    so the tables above describe the dog and not a slightly larger one."""
    mesh = body.data
    n = len(mesh.vertices)
    target = ph.coords(mesh).copy()
    co = target.copy()
    edges = np.array([e.vertices[:] for e in mesh.edges])
    length = np.linalg.norm(target[edges[:, 0]] - target[edges[:, 1]], axis=1)
    shortest = np.full(n, np.inf)
    for side in (0, 1):
        np.minimum.at(shortest, edges[:, side], length)
    for _ in range(rounds):
        mesh.vertices.foreach_set("co", co.ravel())
        mesh.update()
        limit = ph.coords(body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)[:n]   # cage verts come first
        move = co + 0.7 * (target - limit) - target
        # Trap: unbounded, this folds the cage wherever rings sit close together (lids, nostrils, the
        # rims of holes). No vertex may leave its place by more than a third of its shortest edge.
        far = np.linalg.norm(move, axis=1)
        co = target + move * np.minimum(1, FIT_REACH * shortest / np.maximum(far, 1e-9))[:, None]
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.update()


def cage_object(coll):
    bm, eyeball = build_cage()
    mesh = bpy.data.meshes.new(ph.BODY)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))   # flat shading would split verts in the GLB
    mesh.use_mirror_x = True
    # Sharper where skin meets skin: the lip line and the lid margins. Edit as Edge Crease (Shift+E).
    tags = tags_of(mesh)
    crease = mesh.attributes.new("crease_edge", "FLOAT", "EDGE")
    crease.data.foreach_set("value", [{LIP: .55, EYE_RIM: .5}.get(tags[a], 0.0) if tags[a] == tags[b] else 0.0 for a, b in (e.vertices for e in mesh.edges)])
    body = bpy.data.objects.new(ph.BODY, mesh)
    body["k9_eyeball"] = [float(x) for x in eyeball]
    coll.objects.link(body)
    subdiv = body.modifiers.new("Subdivision", "SUBSURF")
    subdiv.levels = subdiv.render_levels = SUBDIV
    fit_surface(body)
    co = ph.coords(mesh)
    co[:, 2] = np.maximum(co[:, 2], 0)
    mesh.vertices.foreach_set("co", co.ravel())
    return body


def evaluated_mesh(body):
    return body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def smooth_coords(body):
    return ph.coords(evaluated_mesh(body))


def tags_of(mesh):
    out = np.zeros(len(mesh.vertices), dtype=np.int32)
    mesh.attributes["k9_tag"].data.foreach_get("value", out)
    return out


def own_and_dark(mesh):
    """Per-vertex masks from how the cage was built: the dog's own ear and tail skin (D-PARTS-1) and
    the dark of the eyes and nose. Exact, where the dense draft had to guess both from distances."""
    tags, x = tags_of(mesh), ph.coords(mesh)[:, 0]
    own = {"ear-own.L": (tags == EAR_OWN) & (x > 0), "ear-own.R": (tags == EAR_OWN) & (x < 0), "tail-own": tags == TAIL_OWN}
    dark = np.where(np.isin(tags, (EYE_DARK, NOSE_DARK)), 1.0, np.where(tags == EYE_RIM, 0.7, 0.0))
    return {name: mask.astype(float) for name, mask in own.items()}, dark


# ----------------------------------------------------------------------------------------
# Renders: the smooth dog, and the cage as flat faces with its wires, so the topology shows.
# ----------------------------------------------------------------------------------------
LOOK = ("side", "front", "front34", "back34", "head", "top")


MARK = "region.mark."
WIRE_M = 0.0022     # how thick the cage's edges are drawn


def render_dog(body, folder, studio=None, names=LOOK):
    """Each view twice: the smooth dog, then (suffix _wire) the cage as flat faces with its edges."""
    studio = ph.render_views(folder, names, "", studio)
    flat = bpy.data.objects.new("k9_cage_look", body.data.copy())
    wire = bpy.data.objects.new("k9_wire_look", body.data.copy())
    for obj, rgb in ((flat, (.78, .78, .76, 1)), (wire, (.02, .02, .02, 1))):
        bpy.context.scene.collection.objects.link(obj)
        obj.shape_key_clear()
        mat = bpy.data.materials.new(obj.name)
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgb
        mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    flat.data.polygons.foreach_set("use_smooth", [False] * len(flat.data.polygons))
    lines = wire.modifiers.new("Wireframe", "WIREFRAME")
    lines.thickness, lines.use_replace = WIRE_M, True
    body.hide_render = True
    ph.render_views(folder, names, "_wire", studio)
    body.hide_render = False
    for obj in (flat, wire):
        bpy.data.objects.remove(obj)
    return studio


def counts(mesh):
    sides = [len(p.vertices) for p in mesh.polygons]
    return {"quads": sides.count(4), "triangles": sides.count(3), "ngons": sum(s > 4 for s in sides), "vertices": len(mesh.vertices)}


def start_dog():
    units = bpy.context.scene.unit_settings
    units.system, units.scale_length, units.length_unit = "METRIC", 1.0, "MILLIMETERS"   # D-UNIT-1
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    k9.create_master()
    coll = k9.new_dog(ph.BREED)
    rig = k9.dog_rig(coll)
    ph.fit_rig(rig)
    return coll, rig, cage_object(coll)


def dress(coll, rig, body):
    """Weights, fit morphs, regions and colours on a bare cage. Returns what the info file records."""
    bones, w, starved = ph.skin(body, rig)
    own, dark = own_and_dark(body.data)
    offsets = ph.add_fit_morphs(body, rig, bones, w, own)
    regions = ph.add_regions_and_colour(body, bones, w, own, dark)
    assert [md.type for md in body.modifiers] == ["SUBSURF", "ARMATURE"], "the Armature must come after the Subdivision"
    for thing in (coll, rig, rig.data, body, body.data):
        thing[ph.TAG] = True
    return offsets, regions, starved


def look(folder, reference=None):
    coll, rig, body = start_dog()
    if reference:
        shrinkwrap(body, load_reference(reference))
    own, dark = own_and_dark(body.data)
    ph.add_regions_and_colour(body, [], np.zeros((len(body.data.vertices), 0)), own, dark)
    rig.hide_render = True
    render_dog(body, folder)
    smooth = smooth_coords(body)
    print(json.dumps({"k9": "cage-look", **counts(body.data), "selfIntersections": ph.self_hits(evaluated_mesh(body)), "crossedAt": ph.self_hits(evaluated_mesh(body), where=True), "withersM": round(ph.withers_height(smooth), 4),
                      "groundZ": round(float(smooth[:, 2].min()), 4),
                      "sizeM": [round(float(x), 4) for x in smooth.max(axis=0) - smooth.min(axis=0)]}))
    return True


def seed(force):
    if os.path.exists(ph.BLEND) and not force:
        print(json.dumps({"k9": "cage-seed", "ok": False, "error":
                          f"{ph.BLEND} exists and is the source of truth (it may hold hand edits). "
                          "Nothing was changed. Pass --force to rebuild the cage from the script and lose them."}))
        return False
    coll, rig, body = start_dog()
    offsets, regions, starved = dress(coll, rig, body)
    smooth = smooth_coords(body)
    # The seed's own withers, at the section its tables were measured at; ph.withers_height's window
    # (for dogs fitted to a reference) would take in the seed's neck.
    height = float(smooth[np.abs(smooth[:, 1] + 0.185) < 0.012][:, 2].max())
    assert abs(height - ph.WITHERS_M) < 0.01, f"withers at {height:.3f} m, want {ph.WITHERS_M}"
    assert abs(smooth[:, 2].min()) < 0.004, f"paws at z = {smooth[:, 2].min():.4f}, want 0"
    crossed = {"rest": ph.self_hits(evaluated_mesh(body))}
    for key in body.data.shape_keys.key_blocks[1:]:          # and at the end of every fit slider
        key.value = 1.0
        crossed[key.name] = ph.self_hits(evaluated_mesh(body), where=True)
        key.value = 0.0
    assert not any(crossed.values()), f"the smooth surface passes through itself: { {k: v for k, v in crossed.items() if v} }"
    bpy.ops.wm.save_as_mainfile(filepath=ph.BLEND, compress=True)
    info = {
        "k9_placeholder": True,
        "note": "The draft Labrador as SEEDED by make_labrador_cage.py: a low-poly quad cage with a Subdivision "
                "modifier. dogs.blend is the source of truth and may have been edited by hand since; nothing here is approved.",
        "blender": bpy.app.version_string, "breed": ph.BREED, "mesh": ph.BODY,
        "cage": counts(body.data), "subdivision": SUBDIV, "surfaceTriangles": counts(body.data)["quads"] * 4 ** SUBDIV * 2,
        "bones": len(rig.data.bones), "withersM": round(height, 4),
        "restBoundsM": [round(float(x), 4) for x in smooth.max(axis=0) - smooth.min(axis=0)],
        "fit": {control: {"min": lo, "max": hi, "jointOffsetsM": {lo: offsets[lo], hi: offsets[hi]}}
                for control, (lo, hi) in ph.FIT.items()},
        "regions": regions, "regionGroupPrefix": "region.",
        "skin": {"maxInfluences": ph.MAX_INFLUENCES, "unskinnedBones": ["root"], "bonesGivenNearestSkin": starved},
        "check": k9.check_dog(coll),
    }
    with open(ph.INFO, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    print(json.dumps({"k9": "cage-seed", "ok": not k9.errors_of(info["check"]), **info["cage"], "withersM": info["withersM"],
                      "starved": starved, "check": info["check"]}))
    return not k9.errors_of(info["check"])


def open_dog():
    """dogs.blend as it is on disk (the owner's edits included): (collection, rig, cage)."""
    bpy.ops.wm.open_mainfile(filepath=ph.BLEND)
    coll = k9.find_dog(ph.BREED)
    return coll, k9.dog_rig(coll), coll.all_objects[ph.BODY]


def renders():
    """The views a judge walks round, of dogs.blend as it is: smooth, cage wireframe, jaw open, each fit at full."""
    coll, rig, body = open_dog()
    rig.hide_render = True
    studio = render_dog(body, ph.RENDERS)
    shutil.copyfile(os.path.join(ph.RENDERS, "front34.png"), ph.PREVIEW)
    jaw = rig.pose.bones["jaw"]
    jaw.rotation_mode = "XYZ"
    jaw.rotation_euler.x = math.radians(-10)
    ph.render_views(ph.RENDERS, ("head",), "_jaw_open", studio)
    jaw.rotation_euler.x = 0
    for name in (pair[1] for pair in ph.FIT.values()):
        body.data.shape_keys.key_blocks[name].value = 1.0
        ph.render_views(ph.RENDERS, ("side",), "_" + name.replace(".", "-"), studio)
        body.data.shape_keys.key_blocks[name].value = 0.0
    print(json.dumps({"k9": "cage-renders", "ok": True, **counts(body.data), "folder": ph.RENDERS}))
    return True


# ----------------------------------------------------------------------------------------
# One-off: take the shape of a reference surface, keep the cage's topology.
# ----------------------------------------------------------------------------------------
REFERENCE = "Reference"   # hidden collection in dogs.blend holding the surface the cage was wrapped onto


def load_reference(path, name=REFERENCE):
    """Import a reference .glb into the hidden collection `name` (replacing what was there) so the
    owner can switch it on beside the cage. Not a dog collection: Check and Export never see it."""
    home = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if home.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(home)
    for obj in list(home.objects):
        bpy.data.objects.remove(obj)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    meshes = []
    for obj in set(bpy.data.objects) - before:
        # Trap: for a skinned .glb the importer also adds an "Icosphere" mesh as its bone shape.
        if obj.type != "MESH" or obj.name.startswith("Icosphere"):
            bpy.data.objects.remove(obj)
            continue
        obj.modifiers.clear()
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        home.objects.link(obj)
        obj["k9_reference"] = os.path.basename(path)
        meshes.append(obj)
    home.hide_viewport = home.hide_render = True
    return meshes


KEEP = (EYE_DARK, EYE_RIM, NOSE_DARK, EAR_OWN, TAIL_OWN, TOE)   # never wrapped: the cage's own form, carried by the skin round it


def reference_tree(reference):
    """A BVH tree of the reference objects in world space, and the bmesh it was built from (free it when done)."""
    bm = bmesh.new()
    for obj in reference:
        mesh = obj.data.copy()
        mesh.transform(obj.matrix_world)
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
    return BVHTree.FromBMesh(bm), bm


def shrinkwrap(body, reference, rounds=6, reach=0.06, keep=KEEP, whole=None, wrap_whole=True, skip=None):
    """Move the cage so its SUBDIVIDED surface lies on the reference mesh objects (metres, Z up, nose
    to -Y, paws on Z = 0). Each round every cage vertex moves by what its own point of the smooth
    surface is short of the nearest reference point, the moves evened out along the edges so loops
    stay loops. Vertices tagged `keep` (lids, eyeballs, nostrils, nose pad, the ear leather, toes)
    are carried by the skin round them and keep their own form: a generated reference has no lids
    or nostrils, its ears are fused to the head and its toes are one lump, and nearest-point would
    flatten the cage's onto that. Shape keys move with the basis. Returns the mean move in metres.
    Traps: nearest-point only works when the two dogs already stand in the same place and pose; a
    reference further off than `reach` metres is ignored there. The kept ears stay the master's
    shape (an erect or rose ear is a swappable part's job, D-PARTS-1). The rig is NOT refitted and
    the weights are not repainted. `whole` (per cage vertex, 0..1) marks a form, the head, that is
    first moved and sized in one piece to where the reference has it (the first six rounds), never
    turned: a long muzzle offered a flat face turns up into the skull. With `wrap_whole` False it
    then stays the master's form, moved and sized in one piece every round, which is right for a head unlike the master's. fit_to_reference() below is the whole job; this is its wrap.
    `skip` (points -> bool) says which reference points are not body (its tail and ears, which are
    swappable parts): skin that would land there is not wrapped but carried by the skin round it, like
    the kept forms. Without it a tail curled over the croup leaves a lump on the back."""
    tree, bm = reference_tree(reference)

    mesh = body.data
    n = len(mesh.vertices)
    keys = mesh.shape_keys.key_blocks if mesh.shape_keys else []
    start = ph.coords(mesh).copy()
    co = start.copy()
    free = ~np.isin(tags_of(mesh), keep)
    edges = np.array([e.vertices[:] for e in mesh.edges])
    count = np.bincount(edges.ravel(), minlength=n)[:, None]

    def evened(move, times, found):
        for _ in range(times):
            total = np.zeros_like(move)
            np.add.at(total, edges[:, 0], move[edges[:, 1]])
            np.add.at(total, edges[:, 1], move[edges[:, 0]])
            move = np.where(found[:, None], 0.5 * move + 0.5 * total / count, total / count)
        for _ in range(40):                                 # kept skin, and skin with no reference: carried whole by its surroundings
            total = np.zeros_like(move)
            np.add.at(total, edges[:, 0], move[edges[:, 1]])
            np.add.at(total, edges[:, 1], move[edges[:, 0]])
            move = np.where(found[:, None], move, total / count)
        return move

    for key in keys:                                        # the evaluated surface must be the basis, unposed
        key.value = 0.0
    shown = [(md, md.show_viewport) for md in body.modifiers if md.type == "ARMATURE"]
    for md, _ in shown:
        md.show_viewport = False
    # The cage is the same on both sides and must stay so (X-mirror editing, left and right parts),
    # though a generated reference never is: each side takes the mean of the two sides' moves.
    place = {tuple(np.round(c, 4)): i for i, c in enumerate(start)}
    twin = np.array([place.get(tuple(np.round(c * (-1, 1, 1), 4)), -1) for c in start])
    flip = np.array((-1, 1, 1))

    def facing(hit, normal, towards):
        return hit is not None and normal @ Vector(towards) > 0.3

    for turn in range(rounds):
        smooth = evaluated_mesh(body)
        limit, out = ph.coords(smooth)[:n].copy(), ph.coords(smooth, "normal")[:n].copy()   # cage verts come first
        move = np.zeros_like(co)
        found = np.zeros(n, dtype=bool)
        for i in np.nonzero(free)[0]:
            # Trap: the plain nearest point is often the wrong skin (the other leg, the chest behind
            # an elbow). Only reference skin that faces the way this skin faces counts; failing
            # that, what lies straight out or straight in.
            origin, n_i = Vector(limit[i]), Vector(out[i])
            hit, normal = tree.find_nearest(origin, reach)[:2]
            if not facing(hit, normal, n_i):
                rays = [tree.ray_cast(origin, n_i * sign, reach) for sign in (1, -1)]
                rays = [r for r in rays if facing(r[0], r[1], n_i)]
                hit = min(rays, key=lambda r: r[3])[0] if rays else None
            if hit is not None and not (skip is not None and skip(np.array([hit]))[0]):
                move[i] = np.array(hit) - limit[i]
                found[i] = True
        # Stiff first, supple later: the early rounds move whole forms (a head, a thigh) to where
        # the reference has them; only then may single loops settle. Supple from the start folds
        # a muzzle that is much shorter or longer than the master's.
        if whole is not None and (turn < 6 or not wrap_whole):
            part = (whole > 0.5) & free & move.any(axis=1)
            if part.sum() > 20:
                p, q = limit[part], limit[part] + move[part]
                pc, qc = p - p.mean(axis=0), q - q.mean(axis=0)
                grown = float(np.clip(np.sqrt((qc ** 2).sum() / (pc ** 2).sum()), 0.9, 1.12))
                as_one = (limit - p.mean(axis=0)) * grown + q.mean(axis=0) - limit
                move = move + (as_one - move) * whole[:, None]
        move = evened(move, max(2, int(40 * 0.6 ** max(0, turn - 4))), found)
        if (twin >= 0).all():
            move = 0.5 * (move + move[twin] * flip)
        co += move
        # Wrapping bunches the quads up where the reference is narrower; let each vertex slide along
        # the skin towards the middle of its neighbours so the loops stay evenly spaced.
        total = np.zeros_like(co)
        np.add.at(total, edges[:, 0], co[edges[:, 1]])
        np.add.at(total, edges[:, 1], co[edges[:, 0]])
        slide = total / count - co
        slide -= out * (slide * out).sum(axis=1)[:, None]
        slide = np.where(free[:, None], 0.35 * slide, 0)
        if (twin >= 0).all():
            slide = 0.5 * (slide + slide[twin] * flip)
        co += slide
        mesh.vertices.foreach_set("co", co.ravel())
        if keys:
            keys[0].data.foreach_set("co", co.ravel())
        mesh.update()
    bm.free()
    for md, was in shown:
        md.show_viewport = was
    for key in keys[1:]:                                    # a key stores places, not moves: carry each along
        was = np.empty(n * 3, dtype=np.float32)
        key.data.foreach_get("co", was)
        key.data.foreach_set("co", (was.reshape(-1, 3) + co - start).ravel())
    return float(np.linalg.norm(co - start, axis=1).mean())


def mid_contour(meshes, x=0.0007):
    """The outline of the dog where the plane X = x cuts it: an ordered, closed (n, 2) array of (y, z),
    the longest loop of the cut. `meshes` are (mesh, matrix) pairs. Unlike a highest-point-per-station
    profile it follows overhangs (a chin above a forechest), which is what the landmark finder needs.
    Trap: not exactly X = 0. The cage has an edge loop on the middle line and a cut along edges
    comes back in pieces."""
    bm = bmesh.new()
    for mesh, matrix in meshes:                              # Trap: not mesh.copy(): a copy of a keyed mesh leaves a Key with no owner
        first = len(bm.verts)
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts[first:])
    cut = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x, 0, 0), plane_no=(1, 0, 0), dist=1e-7)["geom_cut"]
    edges = [e for e in cut if isinstance(e, bmesh.types.BMEdge)]
    links = {}
    for e in edges:
        a, b = e.verts
        links.setdefault(a, []).append(b)
        links.setdefault(b, []).append(a)
    best, seen = [], set()
    for start in links:
        if start in seen:
            continue
        loop, prev, at = [start], None, start
        seen.add(start)
        while True:
            ahead = [v for v in links[at] if v is not prev and v not in seen]
            if not ahead:
                break
            prev, at = at, ahead[0]
            seen.add(at)
            loop.append(at)
        length = sum((a.co - b.co).length for a, b in zip(loop, loop[1:]))
        if length > (best[0] if best else 0):
            best = (length, [(v.co.y, v.co.z) for v in loop])
    bm.free()
    return np.array(best[1])


def measure(points):
    """Landmarks of a standing dog from its surface points alone, so the master and a reference are
    measured by one rule: y of nose, forepaws, hind paws, rear of the hind paws and tail tip; z of
    the ground, the underline and the back between the legs, and the top of the head; the trunk's
    half width and how far out the paws stand."""
    p = np.asarray(points, float)
    tall = p[:, 2].max()
    feet = np.sort(p[p[:, 2] < 0.04 * tall][:, 1])
    gap = np.diff(feet).argmax()                             # the widest empty stretch parts fore from hind
    front, hind = feet[:gap + 1], feet[gap + 1:]
    core = p[np.abs(p[:, 0]) < 0.04 * tall]
    lo, hi = front.max() + 0.02 * tall, hind.min() - 0.02 * tall
    slabs = [core[(core[:, 1] >= a) & (core[:, 1] < b)][:, 2] for a, b in zip(np.linspace(lo, hi, 9)[:-1], np.linspace(lo, hi, 9)[1:])]
    slabs = [z for z in slabs if len(z)]
    trunk = p[(p[:, 1] > lo) & (p[:, 1] < hi) & (p[:, 2] > 0.5 * tall)]
    return {"y": [p[:, 1].min(), front.mean(), hind.mean(), hind.max(), p[:, 1].max()],
            "z": [0.0, float(np.median([z.min() for z in slabs])), float(np.median([z.max() for z in slabs])), tall],
            "width": float(np.quantile(np.abs(trunk[:, 0]), 0.98)), "pawX": float(np.abs(p[p[:, 2] < 0.04 * tall][:, 0]).mean())}


def reference_points(objects):
    return np.concatenate([[obj.matrix_world @ v.co for v in obj.data.vertices] for obj in objects])


def straighten(reference):
    """Shift a reference's vertices sideways so its middle line lies on X = 0 from nose to tail.
    A generated dog often stands a few degrees askew or off centre, and the cage, which is the same
    on both sides, would be wrapped onto the mean of a left and a right that do not match.
    A shear, not a turn: right for a few degrees, wrong for a head turned well aside."""
    p = reference_points(reference)
    upper = p[p[:, 2] > 0.4 * p[:, 2].max()]                 # the legs' stance must not steer it
    cuts = np.linspace(p[:, 1].min(), p[:, 1].max(), 25)
    slabs = [upper[(upper[:, 1] >= a) & (upper[:, 1] <= b)][:, 0] for a, b in zip(cuts[:-1], cuts[1:])]
    mid = np.array([(x.max() + x.min()) / 2 if len(x) else 0.0 for x in slabs])
    mid = np.convolve(np.pad(mid, 1, mode="edge"), (0.25, 0.5, 0.25), mode="valid")
    for obj in reference:
        to_local = obj.matrix_world.inverted().to_3x3()
        for v in obj.data.vertices:
            y = (obj.matrix_world @ v.co).y
            v.co -= to_local @ Vector((float(np.interp(y, (cuts[:-1] + cuts[1:]) / 2, mid)), 0, 0))
    return round(float(np.abs(mid).max()), 3)


def as_rigid(shape, moved, smallest, largest, also=None):
    """`shape` (n, 3) turned, moved and evenly scaled (between the two limits) to lie where `moved` is, by
    least squares. `also`: other points to carry by the same turn, move and scale, returned instead."""
    a, b = shape - shape.mean(axis=0), moved - moved.mean(axis=0)
    u, s, vt = np.linalg.svd(a.T @ b)
    flip = np.array((1.0, 1.0, np.sign(np.linalg.det(u @ vt))))             # a turn, never a mirror image
    scale = float(np.clip((s * flip).sum() / (a ** 2).sum(), smallest, largest))
    return ((shape if also is None else also) - shape.mean(axis=0)) @ ((u * flip) @ vt) * scale + moved.mean(axis=0)


def fit_to_reference(body, rig, reference, wrap_head=True, coat=6, tail_over_back=False, head_marks=True):
    """Make the dog `body` (a cage with the master's topology and fit keys) and its `rig` the dog of
    the reference mesh objects: warp cage and joints so the landmarks meet (breed_landmarks: nose,
    stop, skull, throat, legs ...), wrap the smooth surface on, keep the warped shape wherever the
    wrap would cross itself, stand it on Z = 0, rebuild every fit key as its old move scaled to the
    new dog, then add the detail layer (add_detail; `coat` is its smoothing). `wrap_head` False
    keeps the master's head as the warp left it, not wrapped. `tail_over_back`: the reference's tail
    lies curled on its croup (breed_landmarks.tail_and_ears). `head_marks` False: the reference's
    head is under a coat, so its stop, jaw, throat, eye and widths are fur, not head. The warp then
    places the head by nose, skull top and nape alone (use it with `wrap_head` False). Returns what it did.
    Why the warp comes first: nearest-point wrapping only works between two dogs that already stand
    in the same place. A long muzzle offered a flat face folds; a muzzle already warped short does not."""
    mesh = body.data
    keys = mesh.shape_keys.key_blocks
    rest = np.array([v.co for v in keys[0].data])
    moves = {key.name: np.array([v.co for v in key.data]) - rest for key in keys[1:]}
    basis = keys[0].name
    off_centre = straighten(reference)
    surface, target = smooth_coords(body), reference_points(reference)
    before, after = measure(surface), measure(target)
    eye = surface[:len(rest)][(tags_of(mesh) == EYE_DARK) & (rest[:, 0] > 0)].mean(axis=0)   # cage verts come first
    marks = (landmarks.find(surface, mid_contour([(evaluated_mesh(body), body.matrix_world)]), before, eye_y=eye[1]),
             landmarks.find(target, mid_contour([(obj.data, obj.matrix_world) for obj in reference]), after, tail_over_back=tail_over_back))
    not_body = landmarks.tail_and_ears(marks[1], after, tail_over_back)
    marks[0]["eye"], marks[1]["eye"] = tuple(eye), landmarks.eye_like(marks[0], eye, marks[1], target)
    tail = np.nonzero(tags_of(mesh) == TAIL_OWN)[0]
    root = surface[tail[np.argsort(rest[tail, 1])[:LEG_N]]].mean(axis=0) * (0, 1, 1)         # the tail's first ring
    marks[0]["tail.root"], marks[1]["tail.root"] = tuple(root), landmarks.tail_root_like(marks[0], root, marks[1], before, after)
    forms = [np.nonzero(np.isin(tags_of(mesh), (EYE_DARK, EYE_RIM)) & (rest[:, 0] * side > 0))[0] for side in (1, -1)] + [np.nonzero(tags_of(mesh) == NOSE_DARK)[0]]
    head_size = marks[1]["skull.side"][0] / marks[0]["skull.side"][0]

    edges = np.array([e.vertices[:] for e in mesh.edges])

    def own_forms(points, which="eyes nose"):
        """Each eye and the nose pad put back in its own form: a warp or a wrap that carries them
        vertex by vertex stretches a round eye into a slit and a nose pad into a plate. The two rings
        of skin round each follow part of the way, so lid and skin do not part."""
        points = points.copy()
        for form in forms[:2] * ("eyes" in which) + forms[2:] * ("nose" in which):
            share = np.zeros(len(points))
            share[form] = 1.0
            for step in (0.6, 0.3):                          # one ring further out each time
                reached = np.zeros(len(points), dtype=bool)
                for a, b in ((0, 1), (1, 0)):
                    reached[edges[share[edges[:, a]] > 0, b]] = True
                share[reached & (share == 0)] = step
            near = np.nonzero(share)[0]
            points[near] += share[near, None] * (as_rigid(rest[form], points[form], 0.6 * head_size, 1.25 * head_size, also=rest[near]) - points[near])
        return points

    muzzle = [round((mk["stop"][1] - mk["nose"][1]) / (mk["skull"][2] - mk["jaw"][2]), 2) for mk in marks]
    report = {"landmarks": {"before": before, "reference": after}, "referenceOffCentreM": off_centre,
              "muzzleLengthPerHeadDepth": {"master": muzzle[0], "reference": muzzle[1]}}

    body.shape_key_clear()
    head = np.zeros(len(rest))
    names = {g.index: g.name for g in body.vertex_groups}
    for v in mesh.vertices:
        head[v.index] = min(1.0, sum(g.weight for g in v.groups if names[g.group].startswith(ph.REGION_BONES["head"] + ("ear",))))
    tall = after["z"][3]
    radius = max(0.03 * tall, 0.012)

    def set_cage(points):
        mesh.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
        mesh.update()

    def hold(amount, hits, turn):
        """`amount` (per cage vertex, 0..1) cut near the crossings `hits`, eased out along the edges:
        halved the first times, then to nothing and wider, so it ends at the safe shape if it must."""
        smooth = smooth_coords(body)[:len(amount)]
        near = (np.linalg.norm(smooth[:, None] - np.array(hits)[None], axis=2) < radius * (1 + 0.3 * turn)).any(axis=1)
        amount = np.where(near, 0.5 * amount if turn < 3 else 0.0, amount)
        for _ in range(2):
            low = amount.copy()
            for a, b in ((0, 1), (1, 0)):
                np.minimum.at(low, edges[:, a], 0.5 + 0.5 * amount[edges[:, b]])
            amount = np.minimum(amount, low)
        return amount

    def settle(place, tries=14):
        """Shrink `place(amount)` back towards the safe shape near crossings until none are left
        (or tries run out). Returns (cage points, crossings left, share of the cage held back)."""
        amount = np.ones(len(stretched))
        for turn in range(tries):
            set_cage(place(amount))
            hits = ph.self_hits(evaluated_mesh(body), where=True)
            if not hits:
                break
            report.setdefault("firstCrossings", sorted(set((round(x, 1), round(y, 1), round(z, 1)) for x, y, z in hits)))
            amount = hold(amount, hits, turn)
        return place(amount), len(hits), round(float((amount < 0.5).mean()), 3)

    # The warp meets every landmark exactly unless that makes the surface cross itself (two landmarks
    # that disagree bend it hard between them); then it is let miss them by more and more.
    # A tail squashed to a stub or stood on end is the likeliest to cross: its landmark is the first to go.
    # Then the eyes and nose pad are left as the warp bent them (the wrap's result still gets their own
    # form back, and is held to this shape wherever that crosses).
    tries = [(without, slack, rigid) for without, slack in (((), 0.0), ((), 0.003), ((), 0.01), (("tail.tip",), 0.0), (("tail.tip",), 0.01), (("tail.tip",), 0.03))
             for rigid in ("eyes nose", "eyes", "nose", "")]
    fur = () if head_marks else ("stop", "jaw", "throat", "eye", "muzzle.side", "skull.side")
    for without, slack, rigid in tries:
        stretch = landmarks.warp(*marks, smooth=slack * tall, without=without + fur)
        stretched = own_forms(stretch(rest), rigid)
        set_cage(stretched)
        report["warp"] = {"slack": slack, "without": list(without), "ownForms": rigid, "crossings": ph.self_hits(evaluated_mesh(body))}
        if not report["warp"]["crossings"]:
            break
    report["meanWrapMoveM"] = round(shrinkwrap(body, reference, rounds=16, reach=0.10 * tall, whole=head, wrap_whole=wrap_head, skip=not_body), 4)
    # Nearest-point wrapping folds the cage where the reference is fused or thin (between toes, at
    # the lips): there the stretched master is kept instead of the wrap.
    wrapped = own_forms(ph.coords(mesh).copy())
    co, left, held = settle(lambda amount: stretched + (wrapped - stretched) * amount[:, None])
    report["crossings"] = {"rest": left} if left else {}
    report["wrapHeldBack"] = held
    set_cage(co)
    ground = float(smooth_coords(body)[:, 2].min())          # paws on the plate
    co[:, 2] -= ground
    set_cage(co)

    scale = np.array([after["width"] / before["width"], (after["y"][2] - after["y"][1]) / (before["y"][2] - before["y"][1]),
                      after["z"][2] / before["z"][2]])
    ends = {}
    for key_name, move in moves.items():                     # a fit move is held back the same way
        ends[key_name], left, held = settle(lambda amount, move=move: co + move * scale * amount[:, None], tries=8)
        if left:
            report["crossings"][key_name] = left
    set_cage(co)
    body.shape_key_add(name=basis)
    for key_name, end in ends.items():
        key = body.shape_key_add(name=key_name)
        key.data.foreach_set("co", end.astype(np.float32).ravel())
        key.value = 0.0                                      # Blender 5 starts a new key at 1.0

    joints = {b.name: stretch(np.array([b.head_local, b.tail_local])) - (0, 0, ground) for b in rig.data.bones}
    with k9.edit_bones(rig) as bones:
        for bone in bones:
            bone.head, bone.tail = joints[bone.name]
    smooth = smooth_coords(body)
    report.update(cage=counts(mesh), backHeightM=round(measure(smooth)["z"][2], 3), fitScale=[round(float(x), 3) for x in scale])
    report["detail"] = add_detail(body, reference, skip=not_body, smooth=coat)
    if report["detail"]["crossings"]:
        report["crossings"]["detail"] = report["detail"]["crossings"]
    return report


DETAIL = "Multires"      # the detail layer: a Multiresolution modifier where the Subdivision was
DETAIL_REACH = 0.03      # how far the detail may stand off the cage's own smooth surface, as a share of the dog's height


def swap_smoothing(body, kind):
    """Replace the cage's smoothing modifier (Subdivision or Multires) by a fresh one of `kind`
    ("SUBSURF" or "MULTIRES") in the same place with the same levels; a Multires starts with no detail.
    Trap: an old Multires is removed with the OPERATOR, which also deletes the detail stored in the
    mesh. modifiers.remove() leaves it there and the next Multires on that mesh would wear it."""
    old = next(md for md in body.modifiers if md.type in ("SUBSURF", "MULTIRES"))
    index = list(body.modifiers).index(old)
    levels, quality = (old.total_levels if old.type == "MULTIRES" else old.levels), old.quality
    with bpy.context.temp_override(object=body, active_object=body):
        bpy.ops.object.modifier_remove(modifier=old.name)
        md = body.modifiers.new(DETAIL if kind == "MULTIRES" else "Subdivision", kind)
        md.quality = quality
        bpy.ops.object.modifier_move_to_index(modifier=md.name, index=index)
        for _ in range(levels if kind == "MULTIRES" else 0):
            bpy.ops.object.multires_subdivide(modifier=md.name, mode="CATMULL_CLARK")
    md.levels = md.render_levels = levels
    if kind == "MULTIRES":
        md.sculpt_levels = levels
    return md


def reshape_detail(body, md, points):
    """Set the Multires top level so the evaluated surface is `points` (one per evaluated vertex, rest shape)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(body.evaluated_get(depsgraph), depsgraph=depsgraph)
    mesh.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    target = bpy.data.objects.new("k9_detail_target", mesh)
    body.users_collection[0].objects.link(target)
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.multires_reshape(modifier=md.name)        # reads the other selected object's vertices
    bpy.data.objects.remove(target)
    bpy.data.meshes.remove(mesh)


def add_detail(body, reference, skip=None, smooth=6):
    """The detail layer. Swaps the cage's Subdivision for a Multires modifier of the same levels and
    sets its top level onto the reference: every point of the smooth surface moves along its own
    normal to the reference skin there (no further than DETAIL_REACH of the dog's height), the moves
    are evened `smooth` times to take out a coat's lumps, and both sides get the mean of the two.
    The cage (the base mesh, its shape keys, weights and regions) is not changed: a person still
    edits the cage, and may sculpt any Multires level. Kept forms (KEEP: eyes, nose pad, ears, tail,
    toes) and reference tail and ears (`skip`) get no detail. Where the detail would make the surface
    cross itself, at rest or at the end of a fit slider, it is taken out there. Returns what it did.
    Why the fit keys still work: Multires stores its detail relative to the smooth surface (tangent
    space), so a key that moves the cage carries the detail with it; measured on the Labrador, a
    key's move through Multires differs from the same move through plain Subdivision by 0.02 mm mean."""
    mesh = body.data
    keys = mesh.shape_keys.key_blocks[1:] if mesh.shape_keys else []
    for key in keys:
        key.value = 0.0
    shown = [(md, md.show_viewport) for md in body.modifiers if md.type == "ARMATURE"]
    for md, _ in shown:
        md.show_viewport = False
    md = swap_smoothing(body, "MULTIRES")
    marker = mesh.attributes.new("k9_keep", "FLOAT", "POINT")     # rides the subdivision: 1 on kept cage vertices
    marker.data.foreach_set("value", np.isin(tags_of(mesh), KEEP).astype(np.float32))
    smooth_mesh = evaluated_mesh(body)
    base, out = ph.coords(smooth_mesh).copy(), ph.coords(smooth_mesh, "normal").copy()
    kept = np.zeros(len(base), dtype=np.float32)
    smooth_mesh.attributes["k9_keep"].data.foreach_get("value", kept)
    mesh.attributes.remove(mesh.attributes["k9_keep"])
    edges = np.array([e.vertices[:] for e in smooth_mesh.edges])
    count = np.bincount(edges.ravel(), minlength=len(base)).astype(float)
    triangles = 2 * len(smooth_mesh.polygons)                # read now: the evaluated mesh is gone after the first reshape

    def mean_of_neighbours(values):
        total = np.zeros_like(values)
        np.add.at(total, edges[:, 0], values[edges[:, 1]])
        np.add.at(total, edges[:, 1], values[edges[:, 0]])
        return total / count

    tall = float(base[:, 2].max())
    reach = DETAIL_REACH * tall
    tree, bm = reference_tree(reference)
    lift, found = np.zeros(len(base)), np.zeros(len(base), dtype=bool)
    for i in np.nonzero(kept < 0.01)[0]:
        origin, n_i = Vector(base[i]), Vector(out[i])
        best = None
        for sign in (1, -1):                                # straight out or straight in, to skin that faces the same way
            hit, normal, _, far = tree.ray_cast(origin, n_i * sign, reach)
            if hit is not None and normal @ n_i > 0.3 and (best is None or far < abs(best[0])):
                best = (sign * far, hit)
        if best is None:
            hit, normal, _, far = tree.find_nearest(origin, reach)
            if hit is not None and normal @ n_i > 0.3:
                best = ((hit - origin) @ n_i, hit)
        if best is not None and not (skip is not None and skip(np.array([best[1]]))[0]):
            lift[i], found[i] = best[0], True
    bm.free()
    for _ in range(60):                                      # no reference there: take the surroundings' lift
        lift = np.where(found, lift, mean_of_neighbours(lift))
    for _ in range(smooth):
        lift = 0.5 * lift + 0.5 * mean_of_neighbours(lift)
    fade = (kept > 0.01).astype(float)                       # none on the kept forms, easing in beside them
    for _ in range(3):
        fade = np.maximum(fade, mean_of_neighbours(fade))
    lift = np.clip(lift * (1 - fade), -reach, reach)
    place = {tuple(np.round(c, 4)): i for i, c in enumerate(base)}
    twin = np.array([place.get(tuple(np.round(c * (-1, 1, 1), 4)), -1) for c in base])
    if (twin >= 0).all():                                    # the cage is the same both sides; a generated reference is not
        lift = 0.5 * (lift + lift[twin])

    radius = max(0.02 * tall, 0.008)
    amount = np.ones(len(base))
    for turn in range(8):
        reshape_detail(body, md, base + out * (lift * amount)[:, None])
        near, crossings = np.zeros(len(base), dtype=bool), 0
        for only in [None, *keys]:
            for key in keys:
                key.value = 1.0 if key == only else 0.0
            shape = evaluated_mesh(body)
            hits = ph.self_hits(shape, where=True)
            if hits:
                crossings += len(hits)
                at = ph.coords(shape)
                for hit in hits[:400]:                       # one at a time: all pairs at once is gigabytes on a bad dog
                    near |= np.linalg.norm(at - np.array(hit), axis=1) < radius * (1 + 0.3 * turn)
        for key in keys:
            key.value = 0.0
        if not crossings:
            break
        amount = np.where(near, 0.5 * amount if turn < 2 else 0.0, amount)
        for _ in range(3):
            amount = np.minimum(amount, mean_of_neighbours(amount))
    for thing, was in shown:
        thing.show_viewport = was
    return {"modifier": md.name, "levels": md.total_levels, "triangles": triangles,
            "meanLiftMm": round(float(np.abs(lift * amount).mean()) * 1000, 2), "maxLiftMm": round(float(np.abs(lift * amount).max()) * 1000, 1),
            "noReference": round(float(1 - found.mean()), 3), "heldBack": round(float((amount < 0.5).mean()), 3), "crossings": crossings}


def add_marks(body):
    """Where a coat's markings go, as vertex groups region.mark.* on the cage (weights 0..1):
    chest, blaze, muzzle, eyebrow.L/.R, sock.front.L/.R, sock.hind.L/.R, belly, saddle, tail-tip.
    Drawn once on the master by where its skin is; every breed is the same cage in the same vertex
    order, so copy_marks() hands a breed the same groups and a white chest lands on its chest.
    The K9 panel exports each as the vertex attribute _REGION_MARK_<NAME> of detail.glb."""
    mesh = body.data
    co, normal = ph.coords(mesh), ph.coords(mesh, "normal")
    x, y, z = np.abs(co[:, 0]), co[:, 1], co[:, 2]
    at = measure(smooth_coords(body))
    nose, fore, hind, _, tail_end = at["y"]
    belly, back = at["z"][1], at["z"][2]
    weight = lambda prefixes: np.array([sum(g.weight for g in v.groups if names[g.group].startswith(prefixes)) for v in mesh.vertices])
    names = {g.index: g.name for g in body.vertex_groups}
    head = np.clip(weight(ph.REGION_BONES["head"] + ("ear",)), 0, 1)
    legs = np.clip(weight(ph.REGION_BONES["legs"]), 0, 1)
    tags = tags_of(mesh)
    eyes = co[np.isin(tags, (EYE_DARK,)) & (co[:, 0] > 0)].mean(axis=0)
    ramp = ph.ramp
    trunk = (1 - head) * (1 - legs)
    marks = {
        "chest": trunk * ramp(y, fore + 0.05, fore - 0.02) * ramp(normal[:, 1], -0.1, -0.5) * ramp(z, belly - 0.04, belly + 0.02) * ramp(z, back - 0.02, back - 0.10),
        "blaze": head * ramp(x, 0.026, 0.012) * ramp(normal[:, 2], 0.0, 0.4) * ramp(y, eyes[1] + 0.09, eyes[1] + 0.05),
        "muzzle": head * ramp(y, eyes[1] - 0.035, eyes[1] - 0.06),
        "belly": trunk * ramp(normal[:, 2], -0.3, -0.7) * ramp(y, fore, fore + 0.06) * ramp(y, hind + 0.04, hind - 0.04),
        "saddle": trunk * ramp(normal[:, 2], 0.1, 0.5) * ramp(y, fore - 0.02, fore + 0.06) * ramp(y, hind + 0.06, hind - 0.02) * ramp(z, back - 0.16, back - 0.10),
        "tail-tip": (tags == TAIL_OWN) * ramp(y, tail_end - 0.14, tail_end - 0.09),
    }
    sock = legs * ramp(z, 0.16, 0.12)
    brow = np.linalg.norm(np.column_stack([x, y, z]) - (eyes + (-0.004, 0.004, 0.024)), axis=1)
    for side, on in ((".L", co[:, 0] > 0), (".R", co[:, 0] < 0)):
        marks["eyebrow" + side] = head * ramp(brow, 0.022, 0.012) * on
        marks["sock.front" + side] = sock * (y < (fore + hind) / 2) * on
        marks["sock.hind" + side] = sock * (y > (fore + hind) / 2) * on
    for name, mask in marks.items():
        group = body.vertex_groups.get(MARK + name) or body.vertex_groups.new(name=MARK + name)
        group.remove(range(len(mask)))
        for i in np.nonzero(mask > 0.01)[0]:
            group.add([int(i)], float(mask[i]), "REPLACE")
    return {name: int((mask > 0.5).sum()) for name, mask in marks.items()}


def copy_marks(master, body):
    """The master's region.mark.* groups onto another dog of the same cage, vertex for vertex."""
    for source in master.vertex_groups:
        if not source.name.startswith(MARK):
            continue
        group = body.vertex_groups.get(source.name) or body.vertex_groups.new(name=source.name)
        group.remove(range(len(body.data.vertices)))
        for v in master.data.vertices:
            for g in v.groups:
                if g.group == source.index:
                    group.add([v.index], g.weight, "REPLACE")


def mark_dogs():
    """--marks: draw the marks on the master in dogs.blend and copy them to every breed in the file."""
    coll, rig, body = open_dog()
    counts_ = add_marks(body)
    others = [o for o in bpy.data.objects if o.type == "MESH" and o is not body and len(o.data.vertices) == len(body.data.vertices) and "k9_tag" in o.data.attributes]
    for other in others:
        copy_marks(body, other)
    bpy.ops.wm.save_mainfile()
    print(json.dumps({"k9": "cage-marks", "ok": all(counts_.values()), "verticesPerMark": counts_, "copiedTo": [o.name for o in others]}))
    return all(counts_.values())


def thin_reference(reference, triangles=40000):
    """Decimate the kept reference: at full size each is ~7 MB inside dogs.blend, and the file is in git."""
    for obj in reference:
        home = obj.users_collection[0]
        md = obj.modifiers.new("thin", "DECIMATE")
        md.ratio = min(1.0, triangles / max(1, len(obj.data.polygons)))
        home.hide_viewport = False                           # Trap: a hidden collection is not evaluated at all
        bpy.context.view_layer.update()
        thin = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        home.hide_viewport = True
        obj.modifiers.clear()
        old, obj.data = obj.data, thin
        bpy.data.meshes.remove(old)


def render_comparison(body, rig, reference, folder):
    """For the owner: the raw reference, the cage and the finished dog from the same camera, side and
    three-quarter, each as its own PNG and joined left to right as compare_<view>.png."""
    global WIRE_M
    views = ("side", "front34", "head")
    home = reference[0].users_collection[0]
    # The studio's cameras are set for a Labrador; a small breed is brought as near as it is small.
    size = float(smooth_coords(body)[:, 2].max()) / 0.73
    was = {name: ph.VIEWS[name] for name in views}, WIRE_M
    WIRE_M *= size
    for name in views:
        at, target, lens = ph.VIEWS[name]
        ph.VIEWS[name] = (tuple(Vector(at) * size), tuple(Vector(target) * size), lens)
    # The head close-up looks at THIS dog's head, from as far as the head is big (a Labrador's from 1.26 m).
    groups = {g.index: g.name for g in body.vertex_groups}
    skull = np.array([v.co for v in body.data.vertices if any(groups[g.group].startswith(ph.REGION_BONES["head"]) and g.weight > 0.5 for g in v.groups)])
    middle, across = (skull.max(axis=0) + skull.min(axis=0)) / 2, float(np.linalg.norm(skull.max(axis=0) - skull.min(axis=0)))
    middle[0] = 0
    ph.VIEWS["head"] = (tuple(middle + np.array((0.75, -1.01, 0.115)) / 1.26 * 4.2 * across), tuple(middle), 150)
    clay = bpy.data.materials.new("k9_reference_clay")
    clay.diffuse_color = (.7, .7, .7, 1)
    for obj in reference:
        obj.data.materials.clear()
        obj.data.materials.append(clay)
    rig.hide_render = True
    studio = render_dog(body, folder, names=views)          # <view>.png and <view>_wire.png
    home.hide_render, body.hide_render = False, True
    ph.render_views(folder, views, "_reference", studio)
    home.hide_render, body.hide_render = True, False
    ph.VIEWS.update(was[0])
    WIRE_M = was[1]
    for obj in studio[1] + [studio[0], bpy.data.objects["studio_floor"]]:   # the studio is not part of dogs.blend
        bpy.data.objects.remove(obj)
    for view in views:
        tiles = []
        for suffix in ("_reference", "_wire", ""):
            image = bpy.data.images.load(os.path.join(folder, view + suffix + ".png"))
            w, h = image.size
            tiles.append(np.array(image.pixels[:], dtype=np.float32).reshape(h, w, 4))
            bpy.data.images.remove(image)
        joined = np.concatenate(tiles, axis=1)
        out = bpy.data.images.new("k9_compare", joined.shape[1], joined.shape[0])
        out.pixels.foreach_set(joined.ravel())
        out.filepath_raw, out.file_format = os.path.join(folder, f"compare_{view}.png"), "PNG"
        out.save()
        bpy.data.images.remove(out)


def detail_dog(force):
    """--detail: the master's detail layer, from its own full-size reference. The cage is not changed."""
    coll, rig, body = open_dog()
    if any(md.type == "MULTIRES" for md in body.modifiers) and not force:
        print(json.dumps({"k9": "cage-detail", "ok": False, "error": f"'{ph.BREED}' already has a Multires detail layer and it may hold sculpting. Nothing was changed. --force replaces it."}))
        return False
    backup = k9.backup_blend()
    # The reference kept in the file by --shrinkwrap: it stands where the cage was fitted to it. (The
    # full-size GLB loaded afresh does not: it was 6 mm off on average and half the skin found nothing.)
    kept = list(bpy.data.collections[REFERENCE].objects)
    home = kept[0].users_collection[0]
    home.hide_viewport = False                               # Trap: a hidden collection is not evaluated at all
    points = reference_points(kept)
    m = measure(points)
    marks = landmarks.find(points, mid_contour([(obj.data, obj.matrix_world) for obj in kept]), m)
    report = add_detail(body, kept, skip=landmarks.tail_and_ears(marks, m))
    home.hide_viewport = True
    folder = os.path.join(os.path.dirname(HERE), "reference", "compare", k9.breed_folder(ph.BREED))
    others = [(obj, obj.hide_render) for obj in bpy.data.objects if obj not in (body, rig, *kept)]
    for obj, _ in others:                                    # every other dog stands on the same spot
        obj.hide_render = True
    render_comparison(body, rig, kept, folder)
    for obj, was in others:
        if obj.name in bpy.data.objects:
            obj.hide_render = was
    rig.hide_render = False
    bpy.ops.wm.save_mainfile()
    print(json.dumps({"k9": "cage-detail", "ok": not report["crossings"], "backup": backup, **report, "compare": folder,
                      "check": k9.check_dog(coll), "next": "export with the K9 panel, then package"}, default=float))
    return not report["crossings"]


def shrinkwrap_dog(path):
    coll, rig, body = open_dog()
    backup = k9.backup_blend()
    reference = load_reference(path)
    report = fit_to_reference(body, rig, reference)
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), "compare", k9.breed_folder(ph.BREED))
    render_comparison(body, rig, reference, folder)
    rig.hide_render = False
    thin_reference(reference)
    bpy.ops.wm.save_mainfile()
    print(json.dumps({"k9": "cage-shrinkwrap", "ok": not report["crossings"], "reference": path, "backup": backup, **report,
                      "compare": folder, "check": k9.check_dog(coll),
                      "next": "the weights were not repainted; look at the dog, then export with the K9 panel"}, default=float))
    return True


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    value = lambda flag: args[args.index(flag) + 1] if flag in args else None
    ph.BLEND = value("--blend") or ph.BLEND                 # try a command on a copy of the dog file
    try:
        if "--look" in args:
            ok = look(value("--look"), value("--shrinkwrap"))
        elif "--seed" in args:
            ok = seed("--force" in args)
        elif "--shrinkwrap" in args:
            ok = shrinkwrap_dog(value("--shrinkwrap"))
        elif "--detail" in args:
            ok = detail_dog("--force" in args)
        elif "--marks" in args:
            ok = mark_dogs()
        elif "--renders" in args:
            ok = renders()
        elif "--verify" in args:
            ok = ph.verify()
        else:
            print("nothing to do: --seed [--force] | --look FOLDER [--shrinkwrap REF.glb] | --shrinkwrap REF.glb | --detail [--force] | --marks | --renders | --verify")
            ok = False
    except Exception:
        import traceback
        traceback.print_exc()
        ok = False
    sys.stdout.flush()
    sys.exit(0 if ok else 1)

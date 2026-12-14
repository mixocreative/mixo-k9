"""CAGE V2 - the v2 base mesh's vertices and quads, numpy only (no Blender). Run it for the selftest.

Job: build_cage() returns the step 1a base of research/base-mesh-v2-plan.md as plain arrays: one closed,
all-quad, exactly symmetric mesh in mm (nose to -Y, Z up, left = +X, paws on Z = 0), with
  - a trunk tube of N-vertex rings from rump to nose, closed by a 6x6 grid at each end;
  - four legs grown out of 4x2-face holes in the tube, with paws and four short toes each;
  - ONE head on the same tube, with the rows only some breeds use: two flews rows above the lip line
    (FLEWS_J), two nose-roll stations (NOSE_ROLL_K) and two extra dewlap stations in the throat (DEWLAP_K);
  - a stand-in face: no eyes, no mouth, no nose pad yet. Step 1b cuts those into the head (budget row "face");
  - the sockets (D-SOCKET-1, spec.json): a 12-vertex ring round a 4x2 patch on each side of the skull and an
    8-vertex ring round a 2x2 patch on the rump, each CLOSED BY ITS OWN PATCH FACES (no hole, no fan).
make_base_v2.py turns the arrays into the Blender mesh; the socket rules below are shared with it.

Why a tube of rings and not a sculpted head: every ring is an edge loop, a hole's rim is an edge loop, and
the only poles are a hole's four corners. That is what keeps the cage all quads and lets step 1b open eye
and mouth holes and grow lid and lip loops inward (the old master's way, which fitting could not add later).

Traps:
  - The socket patches' inner vertices are put LAST in the vertex order (socket_cap_last). A part replaces
    the patch, so the body's own vertices must not depend on whether a patch is there (D-PARTS-3).
  - Step 1b changes the head and so every vertex index after it. Nothing may store 1a vertex indices.
  - The shape tables are the Labrador's (placeholder/labrador_anatomy.py, metres): this file scales them by
    MM once, in trunk_points/leg rings. A new table must go through the same scale.
  - The legs, trunk and cap helpers are ported from placeholder/make_labrador_cage.py (which imports bpy and
    is retired at step 4), not imported from it.
"""
import importlib.util
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.path.join(HERE, "spec.json"), encoding="utf-8"))
_spec = importlib.util.spec_from_file_location("labrador_anatomy", os.path.join(HERE, "..", "placeholder", "labrador_anatomy.py"))
anatomy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(anatomy)
_face = importlib.util.spec_from_file_location("face_v2", os.path.join(HERE, "face_v2.py"))
face_v2 = importlib.util.module_from_spec(_face)
_face.loader.exec_module(face_v2)

MM = 1000.0            # the anatomy tables are metres; the cage is mm (D-UNITS-1)
N = 24                 # vertices round the tube; j = 0 is the top centre line, 12 the bottom, 1..11 the left (+X)
LEG_N = 12             # round a leg; index 0 is dead front, turning outward
X, Y, Z = np.eye(3)

# Tube stations, rump to nose: (y of the ring's top, y of its bottom) in metres. Equal = an upright ring; the
# neck rings lean so they fan from the withers to the forechest instead of shearing.
STATIONS = [(.302, .302), (.272, .272), (.223, .223), (.174, .174), (.125, .125), (.076, .076),   # 0-5: hind leg from 1..5
            (.000, .000), (-.070, -.070),                                                        # 6-7: barrel
            (-.130, -.130), (-.161, -.161), (-.192, -.192), (-.215, -.225), (-.238, -.262),       # 8-12: front leg from 8..12
            (-.250, -.282), (-.268, -.302), (-.285, -.320), (-.300, -.335), (-.315, -.348),       # 13-17: neck; 14, 16 the dewlap rows
            (-.330, -.360), (-.357, -.380), (-.384, -.400),                                       # 18-20: occiput; ear patch 18..20
            (-.412, -.418), (-.436, -.440), (-.452, -.455), (-.468, -.469),                       # 21 skull, 22 brow, 23 eye, 24 stop
            (-.480, -.481), (-.492, -.493),                                                       # 25-26: the nose-roll band
            (-.517, -.517), (-.542, -.542), (-.566, -.566)]                                       # muzzle; the last is the nose grid's rim
HIND_K, FRONT_K = (1, 5), (8, 12)
HEAD_K = 18            # faces from this station forward are the head (budget row "head")
EAR_K, EAR_J = (18, 20), (2, 6)   # the ear patch: faces between stations 18..20 and lines 2..6 (4 x 2)
MOUTH_K = 24           # from the stop forward the ring has a lip line, flews above it, a narrower jaw below
DEWLAP_K, NOSE_ROLL_K = (14, 16), (25, 26)
LIP_J = 8              # the line that is the lip line along the muzzle
FLEWS_J = (6, 7)       # the two flews rows: lines just above the lip, close together (a lean breed leaves them flat)
# Head half widths by station y (metres); the BODY table is the neck's, too narrow for the skull's cheek bones.
# Eased from cheek to muzzle over the stop: a width drop inside 16 mm read as a box stuck on a drum (1a sheet).
HEAD_W = [(-.330, .081), (-.342, .080), (-.368, .086), (-.395, .088), (-.420, .083), (-.438, .076), (-.452, .068), (-.468, .060), (-.481, .056)]
# A full, ROUND rump for the tail socket (owner's 1a note: "a box cut off behind the thighs"): narrower, rounder end ring,
# and the rump grid domed well back (RUMP_DOME).
TUNE = {0: dict(zt=.522, zb=.410, w=.080, nt=2.0, nb=2.0), 1: dict(zt=.534, zb=.345, w=.104)}
RUMP_DOME = (0, 52, -8)
# The upper neck thickened into the skull's base (owner's 1a note: "a thin tube under a big skull"): width factor
# and how much lower the throat sits, per neck station.
# The lower jaw made deeper under the lip line (m lower bottom, per head station): the Labrador table's muzzle
# bottom is 1-3 cm under the lip, too thin a jaw to open (1b first try: a paper jaw).
# Deepest just ahead of the mouth corners, where a mandible is deepest (quality pass: 12-14 mm left the jaw a
# thin plate there once the mouth opened).
JAW_DEPTH = {22: .005, 23: .010, 24: .015, 25: .016, 26: .016, 27: .015, 28: .013, 29: .010}
JAW_U = ((1.0, 0.5), (0.66, 0.9), (0.0, 1.0))   # jaw_point: lines LIP_J + 2 .. N / 2
NECK_FILL = {14: (1.04, .000), 15: (1.08, .004), 16: (1.12, .008), 17: (1.14, .012), 18: (1.10, .010), 19: (1.04, .004)}
FLANK_RELAX = 12       # rounds of evening the trunk's faces round each leg's rim (owner's 1a note: big faces at shoulder and hip)
FLANK_REACH = 3        # stations before and after each leg's rim that are evened (was 2)
EYE_FACES = ((22, 23), (2, 3, 4))   # the eye hole: faces between stations 22..24 and lines 2..5 (2 x 3, a 10-vertex rim)
# Where the cornea meets the skin (mm). Lower and further out than anatomy.EYE (41, -452, 697), which sat on the
# top of this head, so the eye looked at the sky through a slit (1b first try).
EYE_MM = (45.0, -454.0, 680.0)
# The brow ridge (brow()): its centre (mm, left), how far it stands out (mm) and its spread (sigma, mm), and the
# way it pushes (out, a little forward, up).
BROW = ((46.0, -444.0, 714.0), 5.0, 11.0)
BROW_DIR = np.array((0.75, -0.25, 0.6)) / np.linalg.norm((0.75, -0.25, 0.6))
# Leg ring heights, top down (the first is the tilted rim on the trunk); two rings at elbow and wrist, stifle and hock.
FRONT_Z = [.296, .262, .222, .175, .132, .108, .080, .058]
HIND_Z = [.330, .296, .262, .222, .178, .140, .112, .084, .060]
TOE_FACES = (LEG_N - 2, LEG_N - 1, 0, 1)          # the paw band's front faces a toe grows from

PIECES = ("trunk", "legs", "head", "socket-caps", "face", "eyeballs", "tongue", "ear-parts", "tail-part")  # k9_piece values; only ever append


def S(v, n=2.2):
    """Signed power: a superellipse coordinate (n > 2 squarer, n < 2 rounder)."""
    return np.sign(v) * np.abs(v) ** (2.0 / n)


def mir(points, side):
    return np.asarray(points, float) * [side, 1, 1]


def ramp(v, a, b):
    """0 at a, 1 at b, smooth between; a may be the larger."""
    t = np.clip((np.asarray(v, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------------------
# Shapes, metres in, mm out: the anatomy tables sampled at the cage's own rings.
# ----------------------------------------------------------------------------------------
def trunk_rows():
    table = np.array(sorted(anatomy.BODY))
    at = lambda y, col: float(np.interp(y, table[:, 0], table[:, col]))
    head_w = np.array(HEAD_W)
    rows = []
    for k, (yt, yb) in enumerate(STATIONS):
        wide = at((yt + yb) / 2, 4)
        ym = yb + (yt - yb) * wide
        row = dict(yt=yt, yb=yb, zt=at(yt, 1), zb=at(yb, 2), w=at(ym, 3), wide=wide, nt=at(ym, 5), nb=at(ym, 6))
        if head_w[-1, 0] <= ym <= head_w[0, 0]:
            row["w"] = float(np.interp(ym, head_w[::-1, 0], head_w[::-1, 1]))
        row.update(TUNE.get(k, {}))
        grow, drop = NECK_FILL.get(k, (1.0, 0.0))
        row["w"] *= grow
        row["zb"] -= drop + JAW_DEPTH.get(k, 0.0)
        rows.append(row)
    return rows


def trunk_point(row, j):
    """Vertex j of a ring (metres): 15 degrees apart from the top centre, down the left side first."""
    t = math.radians(360 / N * j)
    s, c = math.sin(t), math.cos(t)
    e = 2.0 / (row["nt"] if c >= 0 else row["nb"])
    v = math.copysign(abs(c) ** e, c)
    ym, zm = (row[b] + (row[t_] - row[b]) * row["wide"] for t_, b in (("yt", "yb"), ("zt", "zb")))
    far_y, far_z = (row["yt"], row["zt"]) if v >= 0 else (row["yb"], row["zb"])
    return np.array([row["w"] * math.copysign(abs(s) ** e, s), ym + (far_y - ym) * abs(v), zm + (far_z - zm) * abs(v)])


def leg_section(table, z):
    rows = np.array(table)[::-1]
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


def trunk_points():
    """(stations, N, 3) mm. The left half is computed, the right half is its exact mirror."""
    rows = trunk_rows()
    P = np.array([[trunk_point(row, j) for j in range(N)] for row in rows])
    lip = lambda y: float(anatomy.lip_z(y))
    for k in range(len(rows)):
        for j in range(1, N // 2):
            p = P[k, j]
            for table in (anatomy.FRONT_LEG, anatomy.HIND_LEG):   # the shoulder and thigh lie on the trunk's side
                if j <= 8 and p[0] > leg_section(table, p[2])[0] - .02:
                    p[0] = max(p[0], leg_mass_x(table, p[1], p[2]))
            if k >= MOUTH_K:   # the lip line, the two flews rows close above it, a narrower jaw under it
                if j == LIP_J:
                    p[:] = (p[0] - .006, p[1], lip(p[1]))
                elif j == FLEWS_J[1]:
                    p[:] = (p[0] + .002, p[1], lip(p[1]) + .005)
                elif j == FLEWS_J[0]:
                    p[:] = (p[0] + .001, p[1], lip(p[1]) + .012)
                elif j > LIP_J + 1 and k < len(rows) - 1:   # the last ring is the nose grid's rim: its bottom is the front lip
                    p[:] = jaw_point(P[k, LIP_J], rows[k]["zb"], j)
                elif j > LIP_J:
                    p[0] *= .84
            P[k, N - j] = p * [-1, 1, 1]
    return brow(P * MM)


def brow(P):
    """The brow ridge over each eye (mm in, mm out): the skin above and behind the eye pushed out and up by a
    Gaussian, so the eye sits under a ledge in its orbit. Why: on a smooth skull the lids were a button stuck
    on a flat cheek (quality pass). Symmetric: the right side's x is the left's mirror."""
    centre, (out, sigma) = np.asarray(BROW[0], float), BROW[1:]
    d = np.linalg.norm(np.abs(P) * [1, 1, 1] - centre, axis=-1)
    move = out * np.exp(-0.5 * (d / sigma) ** 2)[..., None] * BROW_DIR
    move[..., 0] *= np.sign(P[..., 0])
    return P + move


def jaw_point(lip, zb, j):
    """Line j (LIP_J + 2 .. N / 2) of a muzzle ring, metres: the lower jaw as a U under the lower lip (where
    face_v2.add_mouth puts it, LIP_GAP inside and under the upper lip `lip`): straight down from the lip,
    then rounded under to the bottom line at zb (JAW_U: (share of the lip's x, share of the depth) per line).
    Why: the table's ring ran flat from the lip's side to the midline, so the open jaw read as a slab with a
    flat floor and plate-thin sides (quality pass). Trap: a line tucked inside the lip's x (a round U from
    the lip down) let the lip's inner roll cross the jaw's skin under it once the mouth opened (38 crossings)."""
    x9, z9 = lip[0] - face_v2.LIP_GAP[0] / MM, lip[2] - face_v2.LIP_GAP[1] / MM
    sx, sz = JAW_U[j - LIP_J - 2]
    return np.array([x9 * sx, lip[1], z9 - (z9 - zb) * sz])


def leg_ring(table, z, lean_x=0.0, lean_y=None, square=1.0):
    """A leg's section at height z (metres in), LEG_N points from dead front turning outward (left leg), mm out.
    The ring leans to stay square to the bone where the leg slopes, and by lean_x sideways (the rim on the
    trunk is higher outside than inside)."""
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
    return np.column_stack([x, y, zi]) * MM


def paw_rings(table):
    """Top and sole edge of the paw (mm): a round puck wider and longer than the pastern above it."""
    cx, cy, _, ry = leg_section(table, .04)
    phi = np.arange(LEG_N) * 2 * np.pi / LEG_N
    ring = lambda rx, ry_, z, dy: np.column_stack([cx + rx * S(np.sin(phi), 2.6), cy - .010 + dy - ry_ * S(np.cos(phi), 2.6), np.full(LEG_N, z)])
    return ring(.034, ry + .008, .040, 0) * MM, ring(.036, ry + .011, .003, -.002) * MM


# ----------------------------------------------------------------------------------------
# Topology: a list of points and a list of quads. Every form is a hole, rings grown from its rim, a cap.
# ----------------------------------------------------------------------------------------
class Cage:
    def __init__(self):
        self.co, self.faces, self.piece = [], [], []
        self.groups = {}             # vertex group name -> {vertex: weight}
        self.frames = {}             # eye side -> (centre, gaze, corner axis, up), mm
        self.carry = {}              # cavity vertex -> the lip vertex it moves with under the short muzzle (muzzle_shape)
        self.lid_slots = {}          # "upper.L" -> [[margin, support, inner, outer lid vertex] per slot]

    def add(self, points):
        start = len(self.co)
        self.co.extend(np.asarray(points, float))
        return list(range(start, len(self.co)))

    def quad(self, a, b, c, d, piece):
        self.faces.append((a, b, c, d))
        self.piece.append(piece)
        return len(self.faces) - 1

    def at(self, v):
        return self.co[v]

    def rim(self, faces, u, v):
        """The rim of a set of faces in edge order: from the vertex furthest along `u` from the rim's middle,
        walking toward `v`. Mirror u and v and the mirrored patch gives the mirrored order."""
        count = {}
        for f in faces:
            q = self.faces[f]
            for i in range(4):
                e = tuple(sorted((q[i], q[(i + 1) % 4])))
                count[e] = count.get(e, 0) + 1
        edges = [e for e, n in count.items() if n == 1]
        nbr = {}
        for a, b in edges:
            nbr.setdefault(a, []).append(b)
            nbr.setdefault(b, []).append(a)
        verts = list(nbr)
        middle = np.mean([self.at(x) for x in verts], axis=0)
        unit = lambda w: w / (np.linalg.norm(w) or 1)
        start = max(verts, key=lambda x: unit(self.at(x) - middle) @ np.asarray(u, float))
        order = [start, max(nbr[start], key=lambda x: (self.at(x) - self.at(start)) @ np.asarray(v, float))]
        while len(order) < len(verts):
            order.append(next(x for x in nbr[order[-1]] if x != order[-2]))
        return order

    def open_hole(self, faces, u, v):
        order = self.rim(faces, u, v)
        for f in faces:
            self.faces[f] = None
        return order

    def place(self, ring, points):
        for x, p in zip(ring, points):
            self.co[x] = np.asarray(p, float)

    def grow(self, ring, points, piece):
        """A new ring at `points`, joined to `ring` by quads. Returns (new ring, its quads)."""
        new = self.add(points)
        n = len(ring)
        return new, [self.quad(ring[i], ring[(i + 1) % n], new[(i + 1) % n], new[i], piece) for i in range(n)]

    def cap_grid(self, ring, a, b, piece, corner=0, bulge=(0, 0, 0)):
        """Close a ring of 2(a+b) vertices with an a x b grid of quads. ring[corner] is a grid corner; the
        next `a` edges are the first row. Returns (vertex grid [row][col], face grid)."""
        n = len(ring)
        assert n == 2 * (a + b), (n, a, b)
        at = lambda i: ring[(corner + i) % n]
        grid = [[None] * (a + 1) for _ in range(b + 1)]
        for c in range(a + 1):
            grid[0][c], grid[b][a - c] = at(c), at(a + b + c)
        for r in range(b + 1):
            grid[r][a], grid[b - r][0] = at(a + r), at(2 * a + b + r)
        co = self.at
        for r in range(1, b):
            for c in range(1, a):
                s, t = c / a, r / b                          # a Coons patch of the rim, domed by `bulge`
                p = ((1 - t) * co(grid[0][c]) + t * co(grid[b][c]) + (1 - s) * co(grid[r][0]) + s * co(grid[r][a])
                     - (1 - s) * (1 - t) * co(grid[0][0]) - s * (1 - t) * co(grid[0][a]) - (1 - s) * t * co(grid[b][0]) - s * t * co(grid[b][a]))
                grid[r][c] = self.add([p + np.asarray(bulge, float) * math.sqrt(16 * s * (1 - s) * t * (1 - t))])[0]
        faces = [[self.quad(grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c], piece) for c in range(a)] for r in range(b)]
        return grid, faces

    def tag(self, name, verts, weights=None):
        group = self.groups.setdefault(name, {})
        for i, x in enumerate(verts):
            group[x] = 1.0 if weights is None else weights[i]


def orient(faces, co):
    """Faces turned so every edge is walked once each way and the normals point out (positive volume).
    Why here: the rings are grown in whatever turn their rim had; this is Blender's Recalculate Outside,
    in numpy, so the selftest can check the result without Blender."""
    faces = [list(f) for f in faces]
    by_edge = {}
    for i, f in enumerate(faces):
        for a, b in zip(f, f[1:] + f[:1]):
            by_edge.setdefault(frozenset((a, b)), []).append(i)
    done = [False] * len(faces)
    for seed in range(len(faces)):
        if done[seed]:
            continue
        done[seed], todo = True, [seed]
        while todo:
            i = todo.pop()
            f = faces[i]
            for a, b in zip(f, f[1:] + f[:1]):
                for o in by_edge[frozenset((a, b))]:
                    if done[o]:
                        continue
                    g = faces[o]
                    if any((x, y) == (a, b) for x, y in zip(g, g[1:] + g[:1])):   # same direction: flip it
                        faces[o] = g[::-1]
                    done[o] = True
                    todo.append(o)
    if volume(faces, co) < 0:
        faces = [f[::-1] for f in faces]
    return faces


def volume(faces, co):
    co = np.asarray(co)
    total = 0.0
    for f in faces:
        p = co[list(f)]
        for i in range(1, len(f) - 1):
            total += np.dot(p[0], np.cross(p[i], p[i + 1])) / 6
    return total


def build_cage():
    """The step 1a base. Returns dict(co (V,3) mm, faces (F,4), piece (F,) index into PIECES,
    groups {name: {vertex: weight}}, sockets {name: [ring vertex ids]}, capFaces {name: [face ids]})."""
    cg = Cage()
    P = trunk_points()
    K = len(P)
    V = [cg.add(P[k]) for k in range(K)]
    piece_of = lambda k: "head" if k >= HEAD_K else "trunk"
    F = [[cg.quad(V[k][j], V[k][(j + 1) % N], V[k + 1][(j + 1) % N], V[k + 1][j], piece_of(k)) for j in range(N)] for k in range(K - 1)]
    face = lambda k, j, side: F[k][j] if side > 0 else F[k][N - 1 - j]
    # Both end grids: the top row is ring verts -3..3, so the back's centre lines run onto the tail and the nose.
    rump, rump_faces = cg.cap_grid(V[0], 6, 6, "trunk", corner=N - 3, bulge=RUMP_DOME)
    nose, nose_faces = cg.cap_grid(V[-1], 6, 6, "head", corner=N - 3, bulge=(0, -10, 0))

    # -- the tail socket: the 2x2 patch at the top middle of the rump grid, kept as its own cap
    for r in (0, 1):
        for c in (2, 3):
            cg.piece[rump_faces[r][c]] = "socket-caps"
    tail = [rump[0][3], rump[0][4], rump[1][4], rump[2][4], rump[2][3], rump[2][2], rump[1][2], rump[0][2]]
    sockets = {"tail": tail}
    caps = {"tail": [rump[1][3]]}
    cap_faces = {"tail": [rump_faces[r][c] for r in (0, 1) for c in (2, 3)]}

    for side in (1, -1):
        # -- legs
        for table, (ka, kb), heights in ((anatomy.FRONT_LEG, FRONT_K, FRONT_Z), (anatomy.HIND_LEG, HIND_K, HIND_Z)):
            lean = np.array((.7, 0.0) if table is anatomy.FRONT_LEG else (.45, .22))
            top = leg_ring(table, heights[0], *lean)
            top[:, 1] = np.clip(top[:, 1], (STATIONS[kb][1] - .01) * MM, (STATIONS[ka][1] + .012) * MM)   # the rim stays inside its rings
            ring = cg.open_hole([face(k, j, side) for k in range(ka, kb) for j in (9, 10)], -Y, X * side)
            cg.place(ring, mir(top, side))
            # Trap: the next two rings ease out of the rim's lean. Level rings straight under a leaning rim
            # cross it, and the smooth surface then passes through itself.
            for z, ease in zip(heights[1:3], (.6, .25)):
                ring, _ = cg.grow(ring, mir(leg_ring(table, z, *(lean * ease)), side), "legs")
            for i, z in enumerate(heights[3:]):                # ...and turn square to the bone over the next three
                ring, _ = cg.grow(ring, mir(leg_ring(table, z, square=min(1, (i + 1) / 4)), side), "legs")
            paw_top, paw_sole = paw_rings(table)
            ring, _ = cg.grow(ring, mir(paw_top, side), "legs")
            ring, band = cg.grow(ring, mir(paw_sole, side), "legs")
            sole = np.array([cg.at(x) for x in ring])
            inner, _ = cg.grow(ring, sole.mean(axis=0) + (sole - sole.mean(axis=0)) * .6 - Z * 3, "legs")
            cg.cap_grid(inner, 4, 2, "legs", corner=LEG_N - 2)
            for i, (splay, reach) in zip(TOE_FACES, ((-.4, 11), (-.1, 15), (.1, 15), (.4, 11))):
                add_toe(cg, band[i], np.array((splay * side, -1, 0)) / math.hypot(splay, 1), reach)

        # -- the ear socket: 4 faces down the skull side by 2 along it, kept as its own cap.
        # Ring order (spec.json): front-top corner, down the front edge, back along the bottom, up the back
        # edge, forward along the top: counter-clockwise seen from outside the left ear.
        (ka, kb), (ja, jb) = EAR_K, EAR_J
        line = lambda k, j: V[k][j if side > 0 else (N - j) % N]
        name = "ear.L" if side > 0 else "ear.R"
        cap_faces[name] = [face(k, j, side) for k in range(ka, kb) for j in range(ja, jb)]
        for f in cap_faces[name]:
            cg.piece[f] = "socket-caps"
        ring = ([line(kb, j) for j in range(ja, jb + 1)] + [line(k, jb) for k in range(kb - 1, ka - 1, -1)]
                + [line(ka, j) for j in range(jb - 1, ja - 1, -1)] + [line(k, ja) for k in range(ka + 1, kb)])
        sockets[name] = ring
        caps[name] = [line(k, j) for k in range(ka + 1, kb) for j in range(ja + 1, jb)]

    relax_flanks(cg, V, F)
    add_face(cg, V, F, face, nose, nose_faces)

    # The group says which vertices; the slot (k9_socket_slot, 1 = start vertex) says their order and turn.
    # Trap: the order cannot be a group weight: the tail ring is on the midline and its turn reverses in
    # the mirror, so its weights could never pass the symmetry check.
    for name, ring in sockets.items():
        cg.tag("socket." + name, ring)
    rows = {"loops.flews": [V[k][j] for k in range(MOUTH_K, K) for j in FLEWS_J + tuple(N - j for j in FLEWS_J)],
            "loops.nose-roll": [x for k in NOSE_ROLL_K for x in V[k]],
            "loops.dewlap": [x for k in DEWLAP_K for x in V[k]]}
    for name, verts in rows.items():
        cg.tag(name, verts)
    return compact(cg, sockets, [x for name in caps for x in caps[name]], cap_faces)


def relax_flanks(cg, V, F):
    """Even the trunk's quads round the four leg rims: each nearby trunk vertex moves halfway to its
    neighbours' middle ALONG THE SURFACE (the normal part of the move is dropped), FLANK_RELAX times. The rims,
    the top and bottom lines stay. Why: a leg's rim is placed on the leg, so the trunk faces beside it are left
    stretched (the big light faces of the 1a sheet). Trap: a plain average also pulls each vertex INTO the
    curve, so more rounds shrank the shoulder and hip; that is why the quality pass stopped at 3 rounds and left
    the faces uneven. Tangential rounds keep the shape, so FLANK_RELAX can be as many as evening needs."""
    nbr, touching = {}, {}
    for f in cg.faces:
        if f is None:
            continue
        for a, b in zip(f, f[1:] + f[:1]):
            nbr.setdefault(a, set()).add(b)
            nbr.setdefault(b, set()).add(a)
        for x in f:
            touching.setdefault(x, []).append(f)
    near = set()
    for ka, kb in (HIND_K, FRONT_K):
        for k in range(max(ka - FLANK_REACH, 0), kb + FLANK_REACH + 1):
            for j in list(range(6, 12)) + list(range(13, 19)):
                near.add(V[k][j])
    legs = {x for i, f in enumerate(cg.faces) if f is not None and cg.piece[i] == "legs" for x in f}
    move = [x for x in near if x not in legs and x in nbr]   # rims are leg vertices and stay; a hole's inner vertices are gone
    for _ in range(FLANK_RELAX):
        new = {}
        for x in move:
            p = cg.at(x)
            normal = np.sum([newell([cg.at(y) for y in f]) for f in touching[x]], axis=0)
            normal /= np.linalg.norm(normal)
            step = np.mean([cg.at(y) for y in nbr[x]], axis=0) - p
            new[x] = p + 0.5 * (step - normal * (step @ normal))
        for x, p in new.items():
            cg.co[x] = p


def add_face(cg, V, F, face, nose, nose_faces):
    """Step 1b (face_v2): eyes and eyeballs, mouth and cavity, nose pad and nostrils, tongue."""
    lip = lambda y: float(anatomy.lip_z(y / MM)) * MM
    for side in (1, -1):
        faces = [face(k, j, side) for k in EYE_FACES[0] for j in EYE_FACES[1]]
        frame = face_v2.eye_frame(cg, faces, mir(EYE_MM, side), anatomy.EYE_AXIS, side)
        face_v2.add_eye(cg, faces, frame, side)
        face_v2.add_eyeball(cg, frame, side)
        cg.frames["L" if side > 0 else "R"] = [list(map(float, v)) for v in frame]   # centre, gaze, corner axis, up
    face_v2.add_mouth(cg, V, F, nose, nose_faces, MOUTH_K, LIP_J, N, lip)
    face_v2.add_nose(cg, nose_faces, np.array(anatomy.NOSE) * MM, np.array(anatomy.NOSE_R) * MM, S)
    face_v2.add_tongue(cg, lip, S)


def add_toe(cg, f, forward, reach):
    """A toe out of one face of the paw band: a knuckle ring, a lower, smaller tip ring, the tip's own quad."""
    centre = np.mean([cg.at(x) for x in cg.faces[f]], axis=0)
    ring = cg.open_hole([f], np.cross(forward, Z), Z)
    rim = np.array([cg.at(x) for x in ring])
    ring, _ = cg.grow(ring, centre + (rim - centre) * [.96, .96, .94] + forward * reach * .45 + Z * 1.5, "legs")
    ring, _ = cg.grow(ring, centre + (rim - centre) * [.78, .78, .55] + forward * reach - Z * 7, "legs")
    cg.quad(*ring, "legs")


def compact(cg, sockets, cap_verts, cap_faces):
    """Drop removed faces, put the socket caps' inner vertices last (module Trap), orient the faces out."""
    keep = [i for i, f in enumerate(cg.faces) if f is not None]
    used = sorted({x for i in keep for x in cg.faces[i]})
    last = [x for x in cap_verts if x in set(used)]
    order = [x for x in used if x not in set(last)] + last
    new = {old: i for i, old in enumerate(order)}
    co = np.array([cg.co[x] for x in order])
    faces = orient([[new[x] for x in cg.faces[i]] for i in keep], co)
    return dict(co=co, faces=np.array(faces), piece=np.array([PIECES.index(cg.piece[i]) for i in keep]),
                groups={name: {new[x]: w for x, w in g.items()} for name, g in cg.groups.items()},
                sockets={name: [new[x] for x in ring] for name, ring in sockets.items()},
                slot={new[x]: i + 1 for ring in sockets.values() for i, x in enumerate(ring)},
                capFaces={name: [keep.index(f) for f in fs] for name, fs in cap_faces.items()}, eyes=cg.frames,
                lidSlots={k: [[new[x] for x in slot] for slot in v] for k, v in cg.lid_slots.items()},
                carry={new[x]: new[lip] for x, lip in cg.carry.items()})


# ----------------------------------------------------------------------------------------
# The muzzle shapes: short and long are the two ends of ONE key on the same head (fit.muzzle-length.min/.max),
# never two meshes, so paint, keys and topologyRevision stay the same for every breed.
# ----------------------------------------------------------------------------------------
STOP_Y = -462.0        # mm: the stop, just ahead of the eye holes (ring 24 at -468 is their front rim)
STOP_EASE = 20.0       # mm: the short muzzle's broadening eases in from this far behind the stop; nothing further back moves
MUZZLE_LONG = 1.55     # the long muzzle's length ahead of the stop, as a share of the Labrador's (the short one: SHORT_MAP)
MUZZLE_REACH = 125.0   # mm from the stop to the nose's front: `tip` is 0 at the stop and 1 there, whatever points are passed
MUZZLE_MID_Z = 637.0   # the muzzle's middle line (MUZZLE_MID_Z of the old fits)
# The short muzzle's padding (quality pass; the first short muzzle was the long one squeezed into 44 mm, a box
# framed by a hard ridge where the stop's ring met the squeezed rings):
SHORT_BROAD = (0.06, 0.19)   # width x (1 + a + b * tip): never wider than the eye's ring behind it (wider, it read as a waist round the stop), broad at the nose
SHORT_JOWL = 0.08            # and x (1 + this) more under the muzzle's middle line: padded jowls into the cheeks
SHORT_FILL_MM = 9.0          # the muzzle's top lifted toward the brow at the stop, fading by mid muzzle
SHORT_DOME_MM = 7.0          # the front's edges drawn back by this x (r / 55 mm)^2 at the nose: a rounded, padded front
# The short muzzle's length ahead of the stop: m ahead + (1 - m) tau (1 - exp(-ahead / tau)) mm. Its slope is 1
# at the stop, so the face runs into the muzzle with no kink (a straight 0.35 x squeeze packed the stop ring and
# the two nose-roll rings into 8 mm, and their subdivided surface folded into a ridge round the muzzle, quality
# pass), and falls to m, not to 0, toward the nose. Trap (quality round 2): the first map, 55 (1 - exp(-ahead /
# 60)), had slope 0.115 at the nose, so the front 30 mm of muzzle (lips, nose pad, the cavity's front rings)
# were packed into 4 mm and the open mouth's palate folded into a crease. 125 mm of Labrador muzzle become 51.
SHORT_MAP = (0.3, 20.0)
# How much of its lip's pull-back a mouth cavity vertex takes (muzzle_shape `carry`); the rest by its own place.
# 1 took the cavity's back out through the cheeks behind the mouth corner (886 crossings at the short key).
CARRY = 0.3


def muzzle_shape(co, k, roll=None, carry=None):
    """Points (n,3) mm with the muzzle at k: -1 short (Pug, Bulldog), 0 as built (Labrador), +1 long (Borzoi).
    Short: the muzzle pulled back toward the stop, broadened to the face's width, its top filled up to the
    brow, its front domed, the nose-roll rows (`roll`, 0..1 per point) lifted into a fold. Long: pulled out
    and tapered toward the nose. carry (n,) ints: the point whose place along the muzzle sets each point's
    pull-back (cage["carry"]: a mouth cavity vertex goes back with its lip). Trap (quality round 2): pulled
    back by its own place, the cavity behind a front lip went back less than the lip and the short muzzle's
    mouth was 9 mm deep; opened, its palate and floor met in a crease just behind the lips.
    Why a monotone squeeze along y: stations keep their order, so the key cannot fold the head through itself
    (the dome's draw-back, at most 1.5 x 1.2^2 x SHORT_DOME_MM / MUZZLE_REACH per mm, stays under SHORT_MAP's
    slope at the nose, 0.3).
    Trap: `tip` is measured against MUZZLE_REACH, not the points passed: the same function moves the bone
    heads (make_base_v2.add_fit_keys), and a tip normalised on them put the bones' muzzle elsewhere."""
    co = np.asarray(co, float)
    out = co.copy()
    ahead = np.maximum(STOP_Y - co[:, 1], 0)                 # mm ahead of the stop
    if k < 0:
        m, tau = SHORT_MAP
        at = ahead if carry is None else ahead + CARRY * (ahead[np.asarray(carry)] - ahead)
        short = m * at + (1 - m) * tau * (1 - np.exp(-at / tau))
        out[:, 1] = co[:, 1] + at - ((1 + k) * at - k * short)
    else:
        out[:, 1] = co[:, 1] - k * (MUZZLE_LONG - 1) * ahead
    tip = np.clip(ahead / MUZZLE_REACH, 0, 1)                # 0 at the stop, 1 at the nose
    mid_z = MUZZLE_MID_Z
    if k < 0:
        s = abs(k)
        near = ramp(co[:, 1], STOP_Y + STOP_EASE, STOP_Y - STOP_EASE)      # eased in round the stop, so its ring widens too (no groove)
        eye = ramp(np.linalg.norm(np.abs(co) - EYE_MM, axis=1), 12.0, 20.0)   # the lids keep their shape
        jowl = SHORT_JOWL * np.clip((mid_z + 10 - co[:, 2]) / 40.0, 0, 1)      # the lower muzzle fuller still
        out[:, 0] *= 1 + s * (SHORT_BROAD[0] + SHORT_BROAD[1] * tip + jowl) * near * eye
        top = np.clip((co[:, 2] - mid_z) / 45.0, 0, 1)
        out[:, 2] += s * SHORT_FILL_MM * top * (1 - tip) ** 2 * near * eye
        r = np.hypot(co[:, 0], (co[:, 2] - mid_z) * 1.1) / 55.0
        out[:, 1] += s * SHORT_DOME_MM * np.minimum(r, 1.2) ** 2 * tip ** 1.5
        if roll is not None:
            out[:, 2] += s * 4.0 * np.asarray(roll, float) * (co[:, 2] > mid_z)
    else:
        taper = 1 - k * 0.15 * tip
        out[:, 0] *= taper
        out[:, 2] = mid_z + (co[:, 2] - mid_z) * np.where(ahead > 0, taper, 1)
    return out


# ----------------------------------------------------------------------------------------
# The socket rules (D-SOCKET-1). make_base_v2 runs them on the fitted mesh; tests/guards/base-v2.mjs runs
# the same rules on what make_base_v2 wrote. Each returns a list of plain-words problems.
# ----------------------------------------------------------------------------------------
def newell(points):
    """The area-weighted normal of a closed polygon: its direction is the polygon's turn (right hand)."""
    p = np.asarray(points, float)
    q = np.roll(p, -1, axis=0)
    return np.array([np.sum((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])), np.sum((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])),
                     np.sum((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1]))])


def socket_problems(rings, outward, tol=0.01):
    """rings {name: (n,3) mm in ring order}; outward {name: (3,)} the patch's outward normal."""
    out = []
    for name, rule in SPEC["sockets"].items():
        ring = np.asarray(rings.get(name, []), float)
        if len(ring) != rule["vertices"]:
            out.append(f"socket {name}: {len(ring)} vertices, the spec says {rule['vertices']}")
            continue
        if "mirrorOf" in rule:
            other = np.asarray(rings[rule["mirrorOf"]], float) * [-1, 1, 1]
            off = float(np.abs(other - ring).max()) if len(other) == len(ring) else float("inf")
            if off > tol:
                out.append(f"socket {name}: vertex by vertex not the mirror of {rule['mirrorOf']} ({off:.3f} mm off)")
            continue
        if newell(ring) @ np.asarray(outward[name], float) <= 0:
            out.append(f"socket {name}: winds clockwise seen from outside (the spec says counter-clockwise)")
        if name == "tail":
            if abs(ring[0, 0]) > tol or abs(ring[4, 0]) > tol or ring[0, 2] <= ring[4, 2]:
                out.append("socket tail: vertex 0 is not the top midline vertex")
            if float(np.abs(ring * [-1, 1, 1] - ring[(-np.arange(8)) % 8]).max()) > tol:
                out.append("socket tail: not symmetric about its start vertex")
        else:
            c = rule["corners"]
            if not (ring[c[0], 2] > ring[c[1], 2] and ring[c[0], 1] < ring[c[3], 1]):
                out.append(f"socket {name}: vertex 0 is not the front-top corner")
    return out


def piece_counts(piece):
    return {name: int(np.sum(np.asarray(piece) == i)) for i, name in enumerate(PIECES)}


def budget_problems(counts):
    budget = SPEC["budget"]
    rows = {**budget["rows"], **budget["withoutParts"]}
    out = [f"{name}: {n} quads, over its budget of {rows[name]}" for name, n in counts.items() if n > rows.get(name, 0)]
    if sum(budget["rows"].values()) > budget["totalQuads"]:
        out.append(f"budget rows sum to {sum(budget['rows'].values())}, over the {budget['totalQuads']} total")
    return out


def selftest():
    cage = build_cage()
    co, faces = cage["co"], cage["faces"]
    assert faces.shape[1] == 4, "all quads"
    edges = {}
    for f in faces:
        for a, b in zip(f, np.roll(f, -1)):
            edges.setdefault((int(a), int(b)), 0)
            edges[(int(a), int(b))] += 1
    assert all(n == 1 and edges.get((b, a)) == 1 for (a, b), n in edges.items()), "closed, manifold, one way round"
    assert volume(faces, co) > 0, "normals out"
    assert len(np.unique(faces)) == len(co), "no loose vertices"
    mirrored = co * [-1, 1, 1]
    nearest = np.array([np.min(np.linalg.norm(co - m, axis=1)) for m in mirrored])
    assert nearest.max() < 1e-6, f"symmetric: {nearest.max()} mm off"
    rings = {name: co[ring] for name, ring in cage["sockets"].items()}
    piece = cage["piece"]
    outward = {name: sum(newell(co[faces[f]]) for f in fs) for name, fs in cage["capFaces"].items()}   # from the oriented cap faces
    problems = socket_problems(rings, outward)
    assert not problems, problems
    bad = {**rings, "ear.L": rings["ear.L"][::-1]}             # the rule shown failing once: a reversed ring
    assert socket_problems(bad, outward), "a reversed ear ring must fail"
    assert socket_problems({**rings, "tail": rings["tail"][:7]}, outward), "a 7-vertex tail ring must fail"
    counts = piece_counts(piece)
    assert not budget_problems(counts), budget_problems(counts)
    assert budget_problems({**counts, "legs": 10_000}), "an over-budget piece must fail"
    for k in (-1, 1):                                         # the muzzle keys keep every station in order
        moved = muzzle_shape(co, k)
        still = co[:, 1] > STOP_Y + STOP_EASE + 1
        assert np.allclose(moved[still], co[still], atol=1e-9), "behind the stop nothing moves"
        rows = trunk_points()[:, 0, 1]
        assert np.all(np.diff(muzzle_shape(np.column_stack([np.zeros_like(rows), rows, np.full_like(rows, 700)]), k)[:, 1]) < 0)
    print(json.dumps({"cage_v2": "selftest PASS", "vertices": len(co), "quads": len(faces), **counts}))


if __name__ == "__main__":
    selftest()

"""MOUTH FROM CUT - the owner's mouth cut made a working mouth (research/mouth-part-contract.md, "The short path"). Blender side.

Job: a retopo r3 dog (`<Breed>_r2` with its eyes, lid rig and Multires then Armature; `<Breed>_rig`) in which the owner has
deleted the faces inside the lip line (X-mirror on, corner to corner). The border of that ONE hole is the lip line. This
script builds, all quads and mirrored (rules in mouth_geometry.py, numpy):
  - two inward lip-roll loops and the cavity (palate above, floor below) grown from the border to a throat ring, closed;
  - a separate `tongue` object resting on the floor;
  - the groups mouth.lip.upper / mouth.lip.lower / mouth.cavity.palate / mouth.cavity.floor (weight 1);
  - the jaw rig by base v2's rules (face_rig_v2: jaw_reach, THROAT, the tongue blend): the jaw bone on the corner line at the
    dog's own jaw joint, the tongue bones along the tongue;
  - the `Col` colour: dark lip roll, gum pink cavity, tongue pink (the coat is package_r_dog's, which keeps this `Col`).
Run:  B <cut.blend> --python mouth_from_cut.py -- "<Breed>" --out <mouth.blend> [--shots <dir>] [--tag <name>]
(blender/sim_mouth_cut.py makes a stand-in cut). Prints one MOUTH json line with the gates and exits 1 if one fails:
  all quads, watertight skin and tongue, symmetry 0, no new skin crossings at rest and with the jaw open 25 deg (also none
  of the tongue against the skin), 0 tongue vertices outside the skin, and the blink and eye-turn numbers the same as before.
Traps:
  - The mesh keeps its Multires: the new faces carry no displacement (they are smooth), the old ones keep theirs.
  - Multires does not keep the cage's vertex order: every measure on the evaluated mesh finds vertices by their carried
    group (rig_face_head.eval_group), never by cage index.
  - The Armature modifier normalises weights: the jaw's share is taken from the head's (face_rig_v2.skin's way).
  - Only the rows of the vertices the jaw touches and the new vertices are rewritten, so the eye and lid weights stay as they are.
"""
import argparse
import importlib.util
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, *path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mg = load("mouth_geometry", "mouth_geometry.py")
rfh = load("rig_face_head", "rig_face_head.py")
fr = rfh.fr                                   # one face_rig_v2 for both (rig_face_head swaps its `group` for the evaluated one)

CLEAR_MM = 2.5                                # retopo_face.CAVITY_CLEAR: a cavity point keeps this far off the skin above and below
JAW_OPEN = fr.JAW_OPEN_DEG
LIP_DARK, GUM, TONGUE_PINK, COAT = "#17120f", "#c4707a", "#d98b95", "#d2b27c"   # lip pigment as the eyeballs' DARK; gum, tongue
SKIN = (0, 1)                                 # k9_r1_piece codes of the one closed skin (body, head)
NEW_FACE = 1                                  # the new faces are head skin (retopo_face.PIECE["face"])
JAW_BELOW_MM = 10.0                           # face_rig_v2.skin's: the jaw takes skin from 1 mm under the lip line, fully 10 mm under it
TONGUE_BONES = ("tongue.01", "tongue.02", "tongue.03", "tongue.04")


def linear(hexcolour):
    return np.array([((int(hexcolour[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)])


def read_mesh(me):
    co = fr.coords(me)
    # One row per face, ragged allowed: an owner's hand cage (D-HANDWORK-1) may keep a tri or 5-gon away from the
    # mouth (Dachshund paw soles); the hole walk reads each row's own length. The allQuads gate still reports them.
    quads = np.empty(len(me.polygons), dtype=object)
    quads[:] = [list(p.vertices) for p in me.polygons]
    piece = piece_of(me)
    return co, quads, piece


def piece_of(me):
    """k9_r1_piece per face; a hand cage has no r1 pieces, so all of it is skin piece 0."""
    attr = me.attributes.get("k9_r1_piece")
    return np.array([d.value for d in attr.data]) if attr else np.zeros(len(me.polygons), dtype=int)


def skin_tree(obj):
    """(BVH, positions, triangles) of the evaluated skin (pieces 0 and 1) at the current pose."""
    me = fr.evaluated(obj)
    me.calc_loop_triangles()
    pts = fr.coords(me)
    piece = piece_of(me)
    tris = [tuple(t.vertices) for t in me.loop_triangles if piece[t.polygon_index] in SKIN]
    return BVHTree.FromPolygons([tuple(p) for p in pts], tris), pts, tris


def clear_of_skin(points, tree, up_dir):
    """retopo_face.clear_of_skin: cavity points kept CLEAR_MM off the skin straight under and over them (along the mouth's own
    up, `up_dir`; between the two when there is no room), each lift averaged with its mirror's: the dog's skin is not
    symmetric to the last bit, the head must be."""
    def lift(p):
        down, up = (tree.ray_cast(Vector(p), Vector(up_dir) * s, 50.0)[3] for s in (-1, 1))
        down, up = (50.0 if d is None else d for d in (down, up))
        if down + up < 2 * CLEAR_MM:
            return 0.5 * (down - up)
        return max(CLEAR_MM - down, 0.0) - max(CLEAR_MM - up, 0.0)
    out = np.array(points, float)
    out += np.outer([0.5 * (lift(p) + lift(p * (-1, 1, 1))) for p in out], up_dir)
    return out


def mirror_pairs(co):
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()
    return np.array([kd.find((-p[0], p[1], p[2]))[1] for p in co])


def add_geometry(obj, ring, info, rings_pts):
    """Add the ring vertices and all the new quads to the dog's cage (bmesh), wound to match the skin. Returns
    (ring ids [border, roll 1, roll 2, cavity 1, throat], id of the cap's midline vertex or None, new face count)."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    ids = [list(ring)]
    for pts in rings_pts:
        ids.append(list(range(len(bm.verts), len(bm.verts) + len(pts))))
        for p in pts:
            bm.verts.new(p)
    quads = [q for a, b in zip(ids, ids[1:]) for q in mg.strip(a, b)]
    bm.verts.ensure_lookup_table()
    extra, cap = mg.cap_throat(ids[-1], np.array([bm.verts[i].co[:] for i in ids[-1]]), info, len(bm.verts))
    x_id = len(bm.verts) if extra else None
    for p in extra:
        bm.verts.new(p)
    bm.verts.ensure_lookup_table()
    layer = bm.faces.layers.int["k9_r1_piece"]
    for q in quads + cap:
        bm.faces.new([bm.verts[i] for i in q])[layer] = NEW_FACE
    # wind the new faces like the skin round them: face_cut's flood (cage_v2.orient) over the whole skin, flipping what changed
    bm.faces.ensure_lookup_table()
    skin = [f for f in bm.faces if f[layer] in SKIN]
    co = np.array([v.co[:] for v in bm.verts])
    before = [[v.index for v in f.verts] for f in skin]
    after = mg.cage_v2.orient(before, co)
    for f, a, b in zip(skin, before, after):
        if list(a) != list(b):
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    me.update()
    return ids, x_id, len(quads) + len(cap)


def symmetrize_new(obj, first):
    """New vertices (id >= first) set exactly to their mirror's image, so the cage is symmetric to 0."""
    me = obj.data
    co = fr.coords(me)
    pair = mirror_pairs(co)
    for i in range(first, len(co)):
        j = pair[i]
        if j != i:
            co[i] = 0.5 * (co[i] + co[j] * (-1, 1, 1))
        else:
            co[i][0] = 0.0
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def paint_groups(obj, ids, x_id, n_upper):
    """mouth.lip.upper / .lower (border and the two roll rings), mouth.cavity.palate / .floor (the two back rings and the cap's
    midline vertex), weight 1; the corners belong to both. Returns {group: {vertex: weight}} as face_rig_v2.skin wants the
    upper / lower (depth weights per ring: mouth_geometry.DEPTH)."""
    upper = lambda r: r[:n_upper]
    lower = lambda r: r[n_upper - 1:] + [r[0]]
    spec = {"mouth.lip.upper": [upper(r) for r in ids[:3]], "mouth.lip.lower": [lower(r) for r in ids[:3]],
            "mouth.cavity.palate": [upper(r) for r in ids[3:]] + ([[x_id]] if x_id is not None else []), "mouth.cavity.floor": [lower(r) for r in ids[3:]]}
    for name, rows in spec.items():
        vg = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
        vg.add(sorted({int(v) for row in rows for v in row}), 1.0, "REPLACE")
    depth = lambda part: {int(v): mg.DEPTH[k] for k, r in enumerate(ids) for v in part(r)}
    up, low = depth(upper), depth(lower)
    if x_id is not None:
        up[x_id] = mg.DEPTH[-1]
    return up, low


def tongue_object(rig, rings_pts, info, n_upper, frame):
    """The separate `tongue` object (closed, 8 slots x 5 stations + two capped ends) lying on the cavity floor, built in the
    mouth's own frame and turned back. Returns (object, the stations' middle points, back to front)."""
    local = [np.asarray(r) @ frame.T for r in rings_pts]
    floor_mid = np.array([r[info["midLo"]] for r in local[1:]])    # the floor's midline slot in the roll rings and the cavity
    floor_x = np.ptp(np.vstack([r[n_upper - 1:] for r in local[2:]])[:, 0])
    stations = mg.tongue_stations(floor_mid, floor_x)
    pts, faces, _ = mg.tongue_shell(stations)
    pts = pts @ frame
    faces = mg.cage_v2.orient(faces, pts)
    me = bpy.data.meshes.new("tongue")
    me.from_pydata([tuple(p) for p in pts], [], [tuple(f) for f in faces])
    me.update()
    obj = bpy.data.objects.new("tongue", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = rig
    return obj, np.array([[0.0, y, z] for y, z, _, _ in stations]) @ frame


def place_face_bones(rig, corner_z, centres):
    """The jaw bone on the corner line (x axis through the mouth corners' height) at the dog's own jaw joint; the four tongue
    bones along the tongue's stations `centres` (back to front; fit_rig's rule), roll as the panel's."""
    jaw = rig.data.bones["jaw"]
    shift = Vector((0.0, 0.0, corner_z - jaw.head_local.z))
    heads = {"jaw": (jaw.head_local + shift, jaw.tail_local + shift)}
    for k, name in enumerate(TONGUE_BONES):
        heads[name] = (Vector(centres[k]), Vector(centres[k + 1]))

    def edit(bones):
        for name, (head, tail) in heads.items():
            bones[name].head, bones[name].tail = head, tail
            bones[name].align_roll(Vector((0, -1, 0)) if abs(bones[name].y_axis.z) > 0.9 else Vector((0, 0, 1)))
    fr.with_edit(rig, edit)


def jaw_weights(obj, rig, up, low, upper_ring, first_new):
    """face_rig_v2.skin's jaw rules on the dog: jaw_reach / jaw_side below the lip line, the lower lip and cavity floor the
    same field, the palate's back rings THROAT of the floor under them; only touched and new rows are rewritten."""
    me = obj.data
    bones = [b.name for b in rig.data.bones if b.name != "root"]
    col = {n: i for i, n in enumerate(bones)}
    co = fr.coords(me)
    w = np.zeros((len(co), len(bones)))
    index = {g.index: col[g.name] for g in obj.vertex_groups if g.name in col}
    for v in me.vertices:
        for g in v.groups:
            if g.group in index:
                w[v.index, index[g.group]] = g.weight
    new = np.arange(len(co)) >= first_new
    w[(w.sum(axis=1) <= 1e-6), col["head"]] = 1.0                 # the new vertices: the head's, until the jaw takes its share
    piece = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    head_part = np.zeros(len(co))
    for p in me.polygons:
        if piece[p.index] == 1:
            head_part[list(p.vertices)] = 1.0
    ys, zs = zip(*sorted((co[v][1], co[v][2]) for v in upper_ring))
    lip = lambda y: float(np.interp(y, ys, zs))
    below = np.clip((np.array([lip(y) for y in co[:, 1]]) - 1.0 - co[:, 2]) / JAW_BELOW_MM, 0, 1)
    hinge_y = rig.data.bones["jaw"].head_local.y
    reach = fr.jaw_reach(co, up, hinge_y)
    jaw = reach * below * head_part * fr.jaw_side(me, low, up, below)
    for x in low:
        jaw[x] = reach[x]
    floor = np.array(sorted(low))
    for x, depth in up.items():
        if round(depth, 1) in fr.THROAT:
            under = floor[np.argmin(np.sum((co[floor, :2] - co[x, :2]) ** 2, axis=1))]
            jaw[x] = jaw[under] * fr.THROAT[round(depth, 1)]
    rest = w.copy()
    rest[:, col["jaw"]] = 0
    rest[:, col["head"]] += 1e-9
    touched = jaw > 0
    w[touched] = rest[touched] / rest[touched].sum(axis=1, keepdims=True) * (1 - jaw[touched, None])
    w[touched, col["jaw"]] = jaw[touched]
    w = fr.symmetric(w, co, bones)
    rows = np.nonzero(touched | new)[0]
    r = np.round(w[rows], 6)                                       # the 4 largest, never splitting a tie at the cut
    cut = -np.sort(-r, axis=1)[:, fr.MAX_INFLUENCES - 1:fr.MAX_INFLUENCES]
    keep = (r > cut) | ((r == cut) & ((r >= cut).sum(axis=1, keepdims=True) <= fr.MAX_INFLUENCES))
    keep |= ~keep.any(axis=1, keepdims=True) & (r == r.max(axis=1, keepdims=True))
    sub = np.where(keep, w[rows], 0.0)
    sub /= sub.sum(axis=1, keepdims=True)
    for name in bones:
        vg = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
        vg.remove([int(v) for v in rows])
        for v, x in zip(rows, sub[:, col[name]]):
            if x > 1e-6:
                vg.add([int(v)], float(x), "REPLACE")
    return int(touched.sum())


def weight_tongue(tongue, rig):
    """face_rig_v2.skin's tongue rule: each vertex blended between the two tongue bones whose middles bracket it, measured along
    the tongue's axis (root to tip), not along y: the mouth's frame may be tilted."""
    bones = [rig.data.bones[n] for n in TONGUE_BONES]
    root, tip = np.array(bones[0].head_local), np.array(bones[-1].tail_local)
    axis = (tip - root) / np.linalg.norm(tip - root)
    mids = np.array([(np.array(b.head_local) + np.array(b.tail_local)) / 2 for b in bones]) @ axis
    groups = {n: tongue.vertex_groups.new(name=n) for n in TONGUE_BONES}
    for v in tongue.data.vertices:
        s = np.interp(np.array(v.co) @ axis, mids, np.arange(4))
        k = int(min(s, 2))
        groups[TONGUE_BONES[k]].add([v.index], 1 - (s - k), "REPLACE")
        groups[TONGUE_BONES[k + 1]].add([v.index], s - k, "REPLACE")
    md = tongue.modifiers.new("Armature", "ARMATURE")
    md.object = rig
    md.use_deform_preserve_volume = True


def matte_material():
    """package_r_dog.add_coat's one matte non-metallic material reading `Col` (so the export writes COLOR_0)."""
    mat = bpy.data.materials.get("K9_coat")
    if mat:
        return mat
    mat = bpy.data.materials.new("K9_coat")
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value, shader.inputs["Metallic"].default_value = 0.72, 0.0
    colour = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    colour.layer_name = "Col"
    mat.node_tree.links.new(colour.outputs["Color"], shader.inputs["Base Color"])
    return mat


def paint(obj, tongue):
    """`Col`: coat everywhere, dark eyeballs (package_r_dog.add_coat's), dark lip roll, gum pink cavity; the tongue all tongue pink.
    Blended by group weight. package_r_dog.add_coat keeps an existing `Col`."""
    me = obj.data
    attr = me.color_attributes.get("Col") or me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    rgb = np.tile(linear(COAT), (len(me.vertices), 1))
    for names, hexcolour in ((("eyeball.L", "eyeball.R"), LIP_DARK), (("mouth.lip.upper", "mouth.lip.lower"), LIP_DARK),
                             (("mouth.cavity.palate", "mouth.cavity.floor"), GUM)):
        ids = [obj.vertex_groups[n].index for n in names if n in obj.vertex_groups]  # a hand cage has no eyes yet
        for v in me.vertices:
            weight = max((g.weight for g in v.groups if g.group in ids), default=0.0)
            rgb[v.index] += (linear(hexcolour) - rgb[v.index]) * weight
    attr.data.foreach_set("color", np.hstack([rgb, np.ones((len(rgb), 1))]).astype(np.float32).ravel())
    t = tongue.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    t.data.foreach_set("color", np.tile(np.append(linear(TONGUE_PINK), 1.0), (len(tongue.data.vertices), 1)).astype(np.float32).ravel())
    for o in (obj, tongue):
        if not o.data.materials:
            o.data.materials.append(matte_material())


# ----------------------------------------------------------------------------------------
# Gates
# ----------------------------------------------------------------------------------------
def pair_keys(pairs, pts, tris):
    """Crossing pairs by where their triangles' centres are (rounded 0.01 mm): comparable across a topology change."""
    centre = lambda t: tuple(np.round(pts[list(tris[t])].mean(0), 2))
    return {tuple(sorted((centre(a), centre(b)))) for a, b in pairs}


def crossing_pairs(obj):
    """{(tri a, tri b)} of skin triangle pairs (pieces 0, 1; one diagonal per quad) that cross and share no corner, on the evaluated mesh."""
    tree, pts, tris = skin_tree(obj)
    return {(a, b) for a, b in tree.overlap(tree) if a < b and not set(tris[a]) & set(tris[b])}, pts, tris


def tongue_hits(tongue, obj):
    """Triangle pairs of the evaluated tongue and the evaluated skin that cross."""
    me = fr.evaluated(tongue)
    me.calc_loop_triangles()
    tp = fr.coords(me)
    tt = [tuple(t.vertices) for t in me.loop_triangles]
    tree, pts, tris = skin_tree(obj)
    return len(BVHTree.FromPolygons([tuple(p) for p in tp], tt).overlap(tree)), tp


def inner_tris(obj, pts, tris):
    """The evaluated skin triangles that belong to the mouth: all 3 corners carry the mouth groups' weights summing to 1.
    Summed, not per group: a face between palate and floor (the throat cap) has corners at 0.5 / 0.5 of each."""
    total = {}
    for name in ("mouth.lip.upper", "mouth.lip.lower", "mouth.cavity.palate", "mouth.cavity.floor"):
        for v, w in rfh.eval_group(obj, name, least=1e-6).items():
            total[v] = total.get(v, 0.0) + w
    on = {v for v, w in total.items() if w >= 0.999}
    return [i for i, t in enumerate(tris) if all(v in on for v in t)]


def tongue_outside(obj, tongue):
    """Tongue vertices outside the outer skin (face_rig_v2.skin_outside's rule): the nearest surface is outer skin and the
    vertex lies on its outer side. The mouth's own faces (lips, cavity) are not outer skin."""
    tree, pts, tris = skin_tree(obj)
    mouth = set(inner_tris(obj, pts, tris))
    outer = [t for i, t in enumerate(tris) if i not in mouth]
    outer_tree = BVHTree.FromPolygons([tuple(p) for p in pts], outer)
    tme = fr.evaluated(tongue)
    count = 0
    for v in tme.vertices:
        p = v.co.copy()
        near, out = tree.find_nearest(p), outer_tree.find_nearest(p)
        if out[0] is not None and near[3] is not None and abs(out[3] - near[3]) < 1e-6 and (p - out[0]).dot(out[1]) > 0:
            count += 1
    return count


def jaw_sign(rig, obj):
    """+1 if turning the jaw by +X lowers the lower lip, else -1 (read on the evaluated lip group: Multires reorders vertices)."""
    lower = sorted(rfh.eval_group(obj, "mouth.lip.lower"))
    rest = fr.coords(fr.evaluated(obj))[lower, 2].mean()
    fr.pose(rig, {"jaw": ("X", 10)})
    turned = fr.coords(fr.evaluated(obj))[lower, 2].mean()
    fr.pose(rig, {})
    return 1 if turned < rest else -1


def face_numbers(obj, rig):
    """The blink and eye-turn numbers rig_face_head reports (blink gap and new crossings at a full blink at the smallest clearance
    that does not cross, eye turn hits), measured the way it does."""
    values = [d.value for d in obj.data.attributes["k9_r1_piece"].data]
    attr = obj.data.attributes.new("k9_piece", "INT", "FACE")
    attr.data.foreach_set("value", values)
    geom = rfh.eye_geometry(obj, "L")
    fr.EYE_R_MM = geom["radius"]
    fr.group = rfh.eval_group
    centres = [np.array(rig.data.bones[f"eye.{s}"].head_local) for s in ("L", "R")]
    rest_hits = rfh.eye_crossings(obj, centres)
    both = lambda k: {**fr.blink_turns("L", k), **fr.blink_turns("R", k)}
    for clear in fr.BLINK_CLEAR_MM + rfh.EXTRA_CLEAR_MM:
        fr.set_blink(rig, obj, fr.BLINK_BELOW, clear)
        fr.pose(rig, both(1.0))
        hits = rfh.eye_crossings(obj, centres)
        fr.pose(rig, {})
        if hits <= rest_hits:
            break
    out = {"blinkGapMm": round(rfh.blink_gap(obj, rig, both(1.0)), 3), "blinkCrossings": hits - rest_hits, "blinkClearMm": clear,
           "eyeTurnHits": fr.eye_turn_hits(obj, rig, rfh.PIECE_NAMES)}
    obj.data.attributes.remove(obj.data.attributes["k9_piece"])
    return out


def mouth_gates(obj, rig, tongue, base):
    """Every number of the gates; `base` = (crossing pair count keys of the cut before the mouth)."""
    me = obj.data
    co, quads, piece = read_mesh(me)
    out = {"allQuads": bool(all(len(p.vertices) == 4 for p in me.polygons)),
           "skinOpenEdges": mg.open_edges(quads[np.isin(piece, SKIN)]),
           "tongueOpenEdges": mg.open_edges([tuple(p.vertices) for p in tongue.data.polygons])}
    pair = mirror_pairs(co)
    out["symmetryMm"] = round(float(np.abs(co[pair] * (-1, 1, 1) - co).max()), 5)
    fr.pose(rig, {})
    rest, pts, tris = crossing_pairs(obj)
    keys = pair_keys(rest, pts, tris)
    out["skinCrossingsBefore"], out["skinCrossingsRest"] = len(base), len(rest)
    out["newCrossingsRest"] = len(keys - base)
    out["tongueSkinRest"], out["tongueOutsideRest"] = tongue_hits(tongue, obj)[0], tongue_outside(obj, tongue)
    sign = jaw_sign(rig, obj)
    fr.pose(rig, {"jaw": ("X", sign * JAW_OPEN), **{f"tongue.0{k}": ("X", d) for k, d in zip((2, 3, 4), fr.TONGUE_OUT_DEG)}})
    opened, _, _ = crossing_pairs(obj)
    out["jawOpenDeg"], out["jawSign"] = JAW_OPEN, sign
    out["newCrossingsOpen"] = len(opened - rest)
    out["tongueSkinOpen"], out["tongueOutsideOpen"] = tongue_hits(tongue, obj)[0], tongue_outside(obj, tongue)
    fr.pose(rig, {})
    return out


# ----------------------------------------------------------------------------------------
# Shots
# ----------------------------------------------------------------------------------------
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 520, 400
    sc.display.shading.light, sc.display.shading.color_type = "STUDIO", "VERTEX"
    sc.display.shading.show_cavity = False
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.color = (0.92, 0.92, 0.92)


def shoot(obj, tongue, rig, centre, span, outdir, tag, views, poses):
    """Workbench shots of the dog and tongue: each view (name, direction toward the camera) closed and open."""
    setup_render()
    for o in bpy.data.objects:
        o.hide_render = o not in (obj, tongue)
    cam = bpy.data.objects.new("k9_mouth_cam", bpy.data.cameras.new("k9_mouth_cam"))
    bpy.context.scene.collection.objects.link(cam)
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = 85, 1, 4000
    bpy.context.scene.camera = cam
    paths = []
    for pose_name, turns in poses.items():
        fr.pose(rig, turns)
        for view, direction in views.items():
            cam.location = Vector(centre) + Vector(direction).normalized() * span * 6.0
            cam.rotation_euler = (Vector(centre) - cam.location).to_track_quat("-Z", "Y").to_euler()
            path = os.path.join(outdir, f"{tag}_{view}_{pose_name}.png")
            bpy.context.scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            paths.append(path)
    fr.pose(rig, {})
    bpy.data.objects.remove(cam)
    return paths


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--shots", default=None)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--skip-face-gates", action="store_true", help="skip the blink / eye-turn numbers (slow)")
    args = ap.parse_args(argv)
    obj, rig = bpy.data.objects[f"{args.name}_r2"], bpy.data.objects[f"{args.name}_rig"]
    global SKIN
    if obj.get("k9_r1_ears") == "socket":     # D-HEAD-EARS: the welded ears close the head's ear sockets, so they are skin too
        SKIN = (0, 1, 2, 3)                   # (else each socket ring reads as a hole: Beagle "3 holes", D-CUT-FIRST)
    for m in obj.modifiers:
        if m.type == "MULTIRES":
            m.levels = m.render_levels = m.sculpt_levels = m.total_levels
    co, quads, piece = read_mesh(obj.data)
    try:                                                          # 1. the hole and its ring
        loop = mg.find_hole(quads[np.isin(piece, SKIN)])
        ring, n_upper, info = mg.lip_ring(co, loop)
    except ValueError as e:
        sys.exit(f"mouth_from_cut: {e}")
    before = face_numbers(obj, rig) if not args.skip_face_gates else None
    base_pairs, bpts, btris = crossing_pairs(obj)
    base = pair_keys(base_pairs, bpts, btris)
    normals = np.empty(len(co) * 3)
    obj.data.vertex_normals.foreach_get("vector", normals)
    frame = mg.mouth_frame(mg.hole_normal(co[ring], normals.reshape(-1, 3)[ring]))   # the mouth's own frame: its outward normal is "forward"
    tree = skin_tree(obj)[0]                                      # 2. the rings, kept off the skin
    pts = [clear_of_skin(p, tree, frame[2]) for p in mg.ring_points(co[ring], n_upper, frame)]
    first_new = len(co)
    ids, x_id, n_faces = add_geometry(obj, ring, info, pts)
    symmetrize_new(obj, first_new)
    up, low = paint_groups(obj, ids, x_id, n_upper)               # 3. groups, tongue, rig, colour
    co = fr.coords(obj.data)
    tongue, centres = tongue_object(rig, [co[r] for r in ids[1:]], info, n_upper, frame)
    place_face_bones(rig, float(np.mean([co[ring[0]][2], co[ring[n_upper - 1]][2]])), centres)
    touched = jaw_weights(obj, rig, up, low, [ring[i] for i in range(n_upper)], first_new)
    weight_tongue(tongue, rig)
    paint(obj, tongue)
    gates = mouth_gates(obj, rig, tongue, base)
    gates["jawVertices"], gates["newFaces"] = touched, n_faces
    gates["holeBorder"], gates["ringSlots"] = len(loop), len(ring)
    if before is not None:
        gates["faceBefore"], gates["faceAfter"] = before, face_numbers(obj, rig)
    ok = (gates["allQuads"] and gates["skinOpenEdges"] == 0 and gates["tongueOpenEdges"] == 0 and gates["symmetryMm"] == 0.0
          and gates["newCrossingsRest"] == 0 and gates["newCrossingsOpen"] == 0 and gates["tongueSkinRest"] == 0 and gates["tongueSkinOpen"] == 0
          and gates["tongueOutsideRest"] == 0 and gates["tongueOutsideOpen"] == 0
          and (before is None or gates["faceBefore"] == gates["faceAfter"]))
    gates["pass"] = bool(ok)
    if args.shots:
        shots = os.path.abspath(args.shots)
        os.makedirs(shots, exist_ok=True)
        c = co[ring].mean(axis=0)
        span = float(np.ptp(co[ring][:, 0]))
        sign = gates["jawSign"]
        opened = {"jaw": ("X", sign * JAW_OPEN), **{f"tongue.0{k}": ("X", d) for k, d in zip((2, 3, 4), fr.TONGUE_OUT_DEG)}}
        gates["shots"] = shoot(obj, tongue, rig, c, span, shots, args.tag or args.name.lower().replace(" ", "-"),
                               {"front": (0, -1, 0.1), "q34": (-0.7, -0.8, 0.3)}, {"closed": {}, "open": opened})
    fr.pose(rig, {})
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out, compress=True)
    print("MOUTH " + json.dumps(gates))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

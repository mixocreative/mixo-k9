"""MAKE DOG V2 - a breed fitted from base mesh v2 (plan step 4, DECISIONS D-BASE-2): the v2 base, its ear and
tail parts merged on the sockets, fitted to the breed's target with the fit keys and the one skeleton, then
conformed and given a Multires detail, and every gate measured, the face's too.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B --python blender/make_dog_v2.py -- <breed-id> [--base base_v2.blend] [--out <id>.blend]
      e.g. labrador, french-bulldog (BREEDS below). Prints one JSON line (the report); exit 1 if a gate fails.

Inputs:
  --base   make_base_v2.py's product (default .tmp/dogbuild/v2/base_v2.blend). Read only.
  target   BREEDS[id]["target"]: (build file, object) holding `<Breed>_target`, made by
           reference/set_target.py (mm, tagged region.ear-own.L/.R and region.tail-own). Appended, never edited.
What it does (one function each):
  1. merge_parts: the breed's ear and tail parts (parts_v2.build_part on the socket rings) merged on, skinned
     along their chains (skin_parts, make_parts_v2.skin's rule), the chains laid along them; every shape key carried over
     (a part rides its socket ring's mean move).
  2. fit_global: one uniform scale, a move and the fit-key mix (fit_v2.solve_fit, ICP rounds on the
     smooth surface) baked into Basis; every key keeps its move, scaled. Bones: scaled exactly, then moved
     with their skin (make_dog.move_joints). A breed changes joint positions only: no bone is added or
     re-parented (plan "Skeleton").
  3. conform_v2: the skin (trunk, legs, head) is drawn onto the symmetric target with make_dog.conform
     (legs to their own leg, the head along its normals), the outer face too. The face's inside (cavity,
     inner lips, nostrils: looks_inward), the eyes, the tongue and the parts are NOT drawn: the inside and
     the skin round the eyes follow the skin round them (fit_v2.harmonic), each eye and each part rides its
     ring rigidly (fit_v2.similarity), and so do the bones
     that turn them, so a blink still closes on the eye's corner line (D-FACE-1).
  4. make_dog.fit_base and make_dog.add_detail (the face, shells and parts kept plain).
  5. measure: distance to the target (body, head), crossings at rest and at every key end (shells and
     parts against the body allowed, D-PARTS-3), thinnest parts at 80 mm, symmetry, triangles, and the face
     gates re-run on the fitted dog (face_rig_v2: blink gap, eye turn, mouth open 25 deg with the tongue).
  6. Saves <out> (compressed): collection and objects named as photo_sheet.py expects
     (<Breed>, <Breed>_body, <Breed>_rig, <Breed>_target).
Traps:
  - blender/base_v2/* is read and run only from here. make_parts_v2.py runs main() on import, so it is
    loaded from its source without that last line (load(..., strip_main=True)) for its chain constants.
  - Patch inner vertices come last in the base (D-SOCKET-1), so merging the parts keeps every body index
    below them: cage["lidSlots"] and the face groups stay valid on the merged dog.
  - make_dog's part_mask/crossing helpers know the OLD master's bones; part_mask is swapped for the v2 one
    (pieces from k9_piece) for the build, or fit_base would open every eyeball-in-socket overlap.
  - Not exported and not packaged: this is the switch's proof, nothing ships from it (breeds/ is the catalogue).
"""
import argparse
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
V2 = os.path.join(HERE, "base_v2")


def load(name, path, strip_main=False):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    if strip_main:   # make_parts_v2.py ends in a bare main() call: run its source without it
        source = open(path, encoding="utf-8").read().rstrip()
        assert source.endswith("\nmain()"), "make_parts_v2.py no longer ends in main(): see load()"
        module.__file__ = path
        exec(compile(source[: -len("main()")], path, "exec"), module.__dict__)
        return module
    spec.loader.exec_module(module)
    return module


md = load("make_dog", os.path.join(HERE, "make_dog.py"))
fit = load("fit_v2", os.path.join(HERE, "fit_v2.py"))
cv = load("cage_v2", os.path.join(V2, "cage_v2.py"))
pv = load("parts_v2", os.path.join(V2, "parts_v2.py"))
fr = load("face_rig_v2", os.path.join(V2, "face_rig_v2.py"))
mp = load("make_parts_v2", os.path.join(V2, "make_parts_v2.py"), strip_main=True)
k9, ph = md.k9, md.ph

DOGBUILD = os.path.join(ROOT, ".tmp", "dogbuild")
# Per breed: its name, the catalogue parts it wears, and where its target is (set_target.py's build file).
# Reason per line.
BREEDS = {
    "labrador": dict(name="Labrador", ear="ear-drop", tail="tail-otter",           # photos: soft drop ear on the cheek, otter tail
                     target=("prep-mm.blend", "Labrador_target"),                   # the side-photo target (reference/README: lab "side")
                     lay=("part",)),        # the tail on the target's; set_target's ear tag (above the crown) is skull on a drop-eared dog
    "french-bulldog": dict(name="French Bulldog", ear="ear-erect", tail="tail-bob",  # bat ears, screw/bob tail
                           target=("prep-mv.blend", "French Bulldog_target"),       # the Hunyuan3D-2mv target (D-HEAD-1)
                           lay=("part.L", "part.R", "part"), first_out=0.012),   # bat ears straight off the skull, no collar
}
SKIN = ("trunk", "legs", "head")          # pieces the conform draws onto the target
SHELLS = ("eyeballs", "tongue")
PARTS = ("ear-parts", "tail-part")
ICP_ROUNDS = 8
PAIR_REACH = 0.12                          # of the target's height: a pair further apart is not the same place
STOP = os.environ.get("K9_STOP")            # debugging: "global" or "conform" saves the dog after that step
FACE_BAND = 2                              # edge rings of outer skin round the face's inside that follow it rather than the target
INWARD = 0.08                              # of the height: a normal meeting the dog's own skin this near looks inward (looks_inward)
MIN_CLOUD = 50                             # fewer target points than this tagged as a part: the part is not laid on it
FACING = 0.3                               # a pair's normals must agree this much (not the far side of a leg)


# ---- 1. parts --------------------------------------------------------------------------------------

def coords(mesh):
    out = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def key_coords(kb, n):
    out = np.empty(n * 3, dtype=np.float32)
    kb.data.foreach_get("co", out)
    return out.reshape(-1, 3).astype(float)


def merge_parts(coll, body, rig, cage, ear_id, tail_id):
    """A new body: the base with both ears and the tail merged on their sockets (patches removed), skinned,
    every key carried over, on the same rig with the ear and tail chains laid along the parts. Returns
    (body, {part name: (vertex ids, socket ids, part dict)})."""
    co = coords(body.data)
    faces = [list(p.vertices) for p in body.data.polygons]
    ear = pv.build_part(ear_id, co[cage["sockets"]["ear.L"]])
    tail = pv.build_part(tail_id, co[cage["sockets"]["tail"]])
    right = dict(pv.mirror_part(ear), path=ear["path"] * [-1, 1, 1])     # mirror_part keeps the left path
    parts = [("part.L", ear, cage["sockets"]["ear.L"]), ("part.R", right, cage["sockets"]["ear.R"]),
             ("part", tail, cage["sockets"]["tail"])]
    drop = {f for s in ("ear.L", "ear.R", "tail") for f in cage["capFaces"][s]}
    new_co, new_faces, piece, kept = pv.joined(co, faces, drop, parts)
    mesh = bpy.data.meshes.new("v2_body")
    mesh.from_pydata(new_co.tolist(), [], new_faces)
    mesh.shade_smooth()                             # from_pydata faces are flat: the Multires would show every cage quad
    mesh.update()
    values = [0] * len(body.data.polygons)
    body.data.attributes["k9_piece"].data.foreach_get("value", values)
    own = {"part.L": cv.PIECES.index("ear-parts"), "part.R": cv.PIECES.index("ear-parts"), "part": cv.PIECES.index("tail-part")}
    body_piece = [v for i, v in enumerate(values) if i not in drop]
    attr = mesh.attributes.new("k9_piece", "INT", "FACE")
    attr.data.foreach_set("value", body_piece + [own[p] for p in piece[len(body_piece):]])
    obj = bpy.data.objects.new("v2_body", mesh)
    coll.objects.link(obj)
    old_ids = np.array(sorted(kept, key=kept.get))
    skin_parts(obj, body, kept, parts)
    # every key: the body's vertices as they were, a part's riding its socket ring's mean move
    n = len(body.data.vertices)
    blocks = body.data.shape_keys.key_blocks
    basis = key_coords(blocks[0], n)
    out, start = {}, len(kept)
    for name, part, sock in parts:
        ids = np.arange(start, start + len(part["verts"]))
        out[name] = (ids, np.array([kept[s] for s in sock]), part)
        start += len(part["verts"])
    for kb in blocks:
        at = key_coords(kb, n)
        pts = [at[old_ids]] + [parts[i][1]["verts"] + (at[parts[i][2]] - basis[parts[i][2]]).mean(0) for i in range(3)]
        key = obj.shape_key_add(name=kb.name)
        key.data.foreach_set("co", np.vstack(pts).astype(np.float32).ravel())
        key.value = 0.0
    obj.data.use_mirror_x = obj.data.use_mirror_topology = True
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = md.LEVELS
    obj.parent = rig
    arm = obj.modifiers.new("Armature", "ARMATURE")
    arm.object = rig
    lay_chains(rig, out)
    bpy.data.objects.remove(body)
    return obj, out


def skin_parts(obj, body, kept, parts):
    """make_parts_v2.skin for an ear pair and a tail at once (its own takes one kind and copies the body's
    groups on every call): the body's weights on its vertices; a part's along its chain by place (t), eased
    from the root bone (head, pelvis) over ROOT_EASE so the ring and the first loops move as one."""
    for g in body.vertex_groups:
        obj.vertex_groups.new(name=g.name)
    for v in body.data.vertices:
        if v.index in kept:
            for g in v.groups:
                obj.vertex_groups[g.group].add([kept[v.index]], g.weight, "REPLACE")
    start = len(kept)
    for name, part, _ in parts:
        kind = "ear" if name.startswith("part.") else "tail"
        chain = [b + name[-2:] for b in mp.CHAINS[kind]] if kind == "ear" else mp.CHAINS[kind]
        w = pv.part_shapes.chain_weights(part["t"], len(chain))
        root = np.clip(1 - part["t"] / mp.ROOT_EASE[kind], 0, 1)
        for i in range(len(part["verts"])):
            obj.vertex_groups[mp.ROOT_BONE[kind]].add([start + i], float(root[i]), "REPLACE")
            for b, wb in zip(chain, w[i]):
                if wb * (1 - root[i]) > 1e-4:
                    obj.vertex_groups[b].add([start + i], float(wb * (1 - root[i])), "REPLACE")
        start += len(part["verts"])


def lay_chains(rig, parts, transform=None):
    """Each part's chain (ear.01-03.L/.R, tail.01-05) along its ring centres, root to tip in equal lengths
    (make_parts_v2.part_rig's rule, on the dog's own rig). `transform`: {part name: 4x4} the part rode."""
    def chain(name):
        return [f"{b}{name[-2:]}" for b in mp.CHAINS["ear"]] if name.startswith("part.") else mp.CHAINS["tail"]
    with k9.edit_bones(rig) as bones:
        for name, (_, _, part) in parts.items():
            path = fit.apply(transform[name], part["path"]) if transform else part["path"]
            names = chain(name)
            ends = pv.along(path, np.linspace(0, 1, len(names) + 1))
            bones[names[0]].use_connect = False     # the root's head is laid, not its parent's tail (make_dog.move_joints' trap)
            for k, b in enumerate(names):
                bones[b].head, bones[b].tail = Vector(ends[k]), Vector(ends[k + 1])
                bones[b].align_roll(Vector((0, -1, 0)) if abs(bones[b].y_axis.z) > 0.9 else Vector((0, 0, 1)))


# ---- pieces per vertex ------------------------------------------------------------------------------

def vertex_pieces(mesh):
    """(n,) the k9_piece name of each vertex; a vertex on a seam (a socket ring) takes the body's piece."""
    values = [0] * len(mesh.polygons)
    mesh.attributes["k9_piece"].data.foreach_get("value", values)
    out = np.array([""] * len(mesh.vertices), dtype=object)
    for poly, v in zip(mesh.polygons, values):
        name = cv.PIECES[v]
        for x in poly.vertices:
            if out[x] in ("", *PARTS):
                out[x] = name
    return out


def part_mask_v2(low):
    """make_dog.part_mask for v2: True on the subdivided dog where a crossing is an allowed overlap (eyeballs,
    tongue, ear and tail parts)."""
    mesh = md.evaluated(low)
    pieces = vertex_pieces(mesh)
    bpy.data.meshes.remove(mesh)
    return np.isin(pieces, SHELLS + PARTS)


def crossings_v2(mesh, names=cv.PIECES):
    """face_rig_v2.crossings, plus an ear or the tail against the body allowed (D-PARTS-3, D-EAR-1: an ear sunk
    into the head is one solid after the union); inside a part, or part against part, still counts."""
    points = [v.co.copy() for v in mesh.vertices]
    tris, piece = fr.tris_of(mesh, names)
    tree = BVHTree.FromPolygons(points, tris)
    count = 0
    for a, b in tree.overlap(tree):
        if a >= b or set(tris[a]) & set(tris[b]):
            continue
        pa, pb = piece[a], piece[b]
        if pa != pb and (pa in SHELLS or pb in SHELLS or (pa in PARTS) != (pb in PARTS)):
            continue
        count += 1
    return count


# ---- 2. global fit ----------------------------------------------------------------------------------

def target_tree(target, skip_own=True):
    """BVHTree of the target, without its own ears and tail (the parts are the dog's), and its points."""
    tp = md.ph.coords(target.data).astype(float)
    target.data.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in target.data.loop_triangles])
    if skip_own:
        own = md.weights(target.data, target.vertex_groups, ("region.ear-own", "region.tail-own")) > 0.5
        tris = tris[~own[tris].any(1)]
    return BVHTree.FromPolygons([tuple(p) for p in tp], [tuple(t) for t in tris]), tp[np.unique(tris)]


def smooth_state(body, key=None):
    for kb in body.data.shape_keys.key_blocks[1:]:
        kb.value = 1.0 if kb.name == key else 0.0
    mesh = md.evaluated(body)
    pts = md.ph.coords(mesh).astype(float)
    normals = md.ph.coords(mesh, "normal").astype(float)
    pieces = vertex_pieces(mesh)
    bpy.data.meshes.remove(mesh)
    for kb in body.data.shape_keys.key_blocks[1:]:
        kb.value = 0.0
    return pts, normals, pieces


def pairs_of(keys):
    """[(i, j)] the .min and .max of each slider among `keys`."""
    return [(i, keys.index(k[:-4] + ".max")) for i, k in enumerate(keys) if k.endswith(".min") and k[:-4] + ".max" in keys]


def fit_global(body, rig, tree, tpoints, report):
    """Step 2: the scale, move and fit-key mix that best lay the smooth base on the target, baked into Basis."""
    keys = [kb.name for kb in body.data.shape_keys.key_blocks if kb.name.startswith("fit.")]
    base, normals, pieces = smooth_state(body)
    deltas = np.array([smooth_state(body, k)[0] - base for k in keys])
    skin = np.isin(pieces, SKIN)
    height = float(tpoints[:, 2].max())
    a = height / float(base[skin, 2].max())
    t = np.array([0.0, tpoints[:, 1].mean() - a * base[skin, 1].mean(), 0.0])
    w = np.zeros(len(keys))
    sample = np.nonzero(skin)[0][::3]
    tsample = tpoints[:: max(1, len(tpoints) // 6000)]
    for _ in range(ICP_ROUNDS):
        now = a * (base + np.tensordot(w, deltas, 1)) + t
        pairs = []
        for i in sample:
            hit = tree.find_nearest(tuple(now[i]))
            if hit[0] is not None and hit[3] < PAIR_REACH * height and hit[1].dot(Vector(normals[i])) > FACING:
                pairs.append((i, np.array(hit[0])))
        kd = kdtree.KDTree(len(sample))
        for j, i in enumerate(sample):
            kd.insert(now[i], j)
        kd.balance()
        for q in tsample:
            _, j, dist = kd.find(q)
            if dist < PAIR_REACH * height:
                pairs.append((sample[j], q))
        a, t, w = fit.solve_fit(base, deltas, pairs, exclusive=pairs_of(keys))
        t[0] = 0.0                                  # the dog stays on X = 0: the sampled pairs are not mirror pairs
    report["globalFit"] = {"scale": round(a, 4), "moveMm": np.round(t, 1).tolist(),
                           "keys": {k: round(float(v), 3) for k, v in zip(keys, w) if v > 0.005}}
    # bake: Basis = a (C + sum w D) + t on the cage; every key keeps its move, scaled
    n = len(body.data.vertices)
    blocks = body.data.shape_keys.key_blocks
    cage = key_coords(blocks[0], n)
    moves = {kb.name: key_coords(kb, n) - cage for kb in blocks[1:]}
    new = a * (cage + sum(w[i] * moves[k] for i, k in enumerate(keys))) + t
    blocks[0].data.foreach_set("co", new.astype(np.float32).ravel())
    for kb in blocks[1:]:
        kb.data.foreach_set("co", (new + a * moves[kb.name]).astype(np.float32).ravel())
    body.data.vertices.foreach_set("co", new.astype(np.float32).ravel())
    body.data.update()
    scaled = a * cage + t
    with k9.edit_bones(rig) as bones:                 # the uniform scale is exact for every bone, roll unchanged
        for b in bones:
            roll = b.roll
            b.head, b.tail = Vector(a * np.array(b.head) + t), Vector(a * np.array(b.tail) + t)
            b.roll = roll
    md.move_joints(rig, body, scaled, new, {})
    return new, height


# ---- 3. conform --------------------------------------------------------------------------------------

def neighbours(edges, mask):
    """Vertices joined by an edge to `mask` but not in it."""
    touch = edges[mask[edges].any(1) & ~mask[edges].all(1)]
    return np.setdiff1d(touch.ravel(), np.nonzero(mask)[0])


def looks_inward(mesh, points, height):
    """(n,) True where a vertex's outward normal runs into the dog's own cage within INWARD of its height:
    the mouth's cavity, the inner lips, the nostrils, the lids' inner rings. These are not drawn onto the
    target (it has no mouth inside); the outer face is, so a short muzzle takes the target's flat face."""
    normals = np.empty(len(points) * 3)
    mesh.vertex_normals.foreach_get("vector", normals)
    normals = normals.reshape(-1, 3)
    tree = BVHTree.FromPolygons([tuple(p) for p in points], [tuple(p.vertices) for p in mesh.polygons])
    reach = INWARD * height
    return np.array([tree.ray_cast(tuple(p + 0.05 * n), tuple(n), reach)[0] is not None for p, n in zip(points, normals)])


def eye_units(body):
    """{side: vertex mask} of each eye as one rigid unit: eyeball, socket wall, lids."""
    out = {}
    for s in ("L", "R"):
        names = (f"eyeball.{s}", f"eye.socket.{s}", f"lid.upper.{s}", f"lid.lower.{s}", f"lid.margin.upper.{s}",
                 f"lid.margin.lower.{s}", f"eye.lid-faces.{s}")
        out[s] = md.weights(body.data, [g for g in body.vertex_groups if g.name in names], names) > 0
    return out


def shape_parts(points, parts, target, height, lay, first_out=None):
    """Each part whose target has it (region.ear-own.L/.R, region.tail-own: set_target.py tags only upright ears
    and a tail behind the croup) laid along it, ring by ring (fit_v2.shape_rings), at least as thick as the
    print rules ask (make_dog.ear_least, TAIL_PRINT). In place on `points`. Returns {part: what was done}."""
    out = {}
    tags = {"part.L": "region.ear-own.L", "part.R": "region.ear-own.R", "part": "region.tail-own"}
    tp = md.ph.coords(target.data).astype(float)
    for name, (ids, sock, part) in parts.items():
        if name not in lay:
            out[name] = "kept: the breed does not lay it on the target (BREEDS lay)"
            continue
        cloud = tp[md.weights(target.data, target.vertex_groups, (tags[name],)) > 0.5]
        if len(cloud) < MIN_CLOUD:
            out[name] = f"kept: the target has {len(cloud)} points tagged {tags[name]}"
            continue
        ear = name.startswith("part.")
        count = pv.EAR_RINGS if ear else pv.TAIL_RINGS
        assert len(ids) == 8 * count + (3 if ear else 1), "parts_v2 changed its vertex layout: rings, then (ear) 2 step-down middles, then the tip"
        rings = [points[ids[8 * k:8 * k + 8]] for k in range(count)]
        least = md.ear_least(count, height) if ear else np.full(count, md.TAIL_PRINT * height / md.PRINT_HEIGHT)
        out_mm = first_out * height if (ear and first_out) else None
        new, tip = fit.shape_rings(rings, points[ids[-1]], points[sock].mean(0), cloud, least, pv.GROW, first_out=out_mm)
        for k, ring in enumerate(new):
            points[ids[8 * k:8 * k + 8]] = ring
        points[ids[-1]] = tip
        out[name] = {"laidOnPoints": len(cloud), "ringWidthsMm": fit.shape_rings.widths}
    return out


def hang_ears(points, parts, tree, height, lay):
    """An ear not laid on the target (a drop ear) moved out sideways, its root ring staying, until none of its
    skin is inside the target's head and it hangs md.EAR_GAP (at 80 mm) off it: the head is conformed wider
    than the base's, and the ear, riding its ring, sank into the cheek (earGap 0.02 mm). In place. Returns
    {part: mm moved}."""
    out = {}
    gap = md.EAR_GAP * height / md.PRINT_HEIGHT
    for name, (ids, sock, part) in parts.items():
        if not name.startswith("part.") or name in lay:
            continue
        side = np.sign(points[ids, 0].mean())
        flap = ids[part["t"] > 0.2]
        worst = 0.0
        for p in points[flap]:
            hit = tree.find_nearest(tuple(p))
            if hit[0] is not None:
                inside = (np.array(hit[0]) - p) @ np.array(hit[1]) > 0      # the target's skin faces away from p: p is inside
                worst = max(worst, hit[3] + gap if inside else gap - hit[3])
        ease = np.clip(part["t"] / 0.3, 0, 1)            # nothing at the root ring, all of it from 30 % of the way out
        points[ids, 0] += side * worst * ease
        out[name] = round(float(worst), 1)
    return out


def conform_v2(body, rig, sym, target, parts, height, report, sym_target, lay, first_out=None):
    """Step 3. Returns (points before, points after, the vertices kept as placed, {name: 4x4} each rigid ride)."""
    mesh = body.data
    placed = coords(mesh)
    n = len(placed)
    edges = np.array([e.vertices[:] for e in mesh.edges])
    pieces = np.array([""] * n, dtype=object)
    values = [0] * len(mesh.polygons)
    mesh.attributes["k9_piece"].data.foreach_get("value", values)
    for poly, v in zip(mesh.polygons, values):
        for x in poly.vertices:
            if pieces[x] in ("", *PARTS):
                pieces[x] = cv.PIECES[v]
    part_own = np.zeros(n, bool)
    for ids, _, _ in parts.values():
        part_own[ids] = True
    units = eye_units(body)
    any_eye = units["L"] | units["R"]
    face = (pieces == "face") & ~any_eye & looks_inward(mesh, placed, height)     # cavity, inner lips, nostrils
    locked = np.nonzero(face | any_eye | np.isin(pieces, SHELLS) | part_own)[0]
    mirror = md.mirror_map(placed, 0.05)
    legs, cut = md.split_legs(body, target, height)
    report["legsApart"] = bool(legs)
    placed = md.symmetrize(md.move_legs(placed, legs, cut), mirror)
    head = (md.weights(mesh, body.vertex_groups, md.HEAD_BONES) > 0.5) & ~part_own
    shaped = md.conform(body, placed, sym, locked, legs, head, 0.08 * height)
    # the face's inside (cavity, inner lips, nostrils) follows the outer skin round it (an evened fill of
    # its moves), each eye then rides its ring whole, and the tongue the mouth's cavity.
    # FACE_BAND rings of outer skin round the inside are filled too: conformed one by one, the skin at the
    # lip's edge went to the target while the lip's inside kept its shape, and the lip stood out as a fin
    band = face | any_eye                  # the skin round each eye is filled too: conformed, it crossed the lids
    for _ in range(FACE_BAND):
        band |= np.isin(np.arange(n), edges[band[edges].any(1)].ravel()) & np.isin(pieces, ("head", "face")) & ~any_eye
    move = np.where((band | part_own)[:, None], 0.0, shaped - placed)
    move = fit.harmonic(move, ~band | part_own, edges)
    shaped[band] = placed[band] + move[band]
    tongue = pieces == "tongue"
    cavity = np.nonzero(face & ~any_eye & (placed[:, 2] < placed[tongue, 2].max() + 5.0) &
                        (np.abs(placed[:, 1] - placed[tongue, 1].mean()) < np.ptp(placed[tongue, 1])))[0]
    shaped[tongue] = fit.apply(fit.similarity(placed[cavity], shaped[cavity]), placed[tongue])
    rides = {}
    for s, unit in units.items():
        ring = neighbours(edges, unit)
        rides[f"eye.{s}"] = fit.similarity(placed[ring], shaped[ring])
        shaped[unit] = fit.apply(rides[f"eye.{s}"], placed[unit])
    for name, (ids, sock, _) in parts.items():
        # the socket ring rides with its part, whole: conformed one by one its 12 vertices bent, and the
        # step-down band between it and the part's first ring folded (Labrador drop ear, 244 pairs)
        rides[name] = fit.similarity(placed[sock], shaped[sock])
        shaped[ids] = fit.apply(rides[name], placed[ids])
        shaped[sock] = fit.apply(rides[name], placed[sock])
    report["partsShaped"] = shape_parts(shaped, parts, sym_target, height, lay, first_out)
    report["earsOut"] = hang_ears(shaped, parts, sym, height, lay)
    shaped = md.symmetrize(shaped, mirror)
    far = np.linalg.norm(shaped - placed, axis=1)
    report["conformMovedMm"] = md.stats(far)
    plain = np.isin(pieces, SHELLS) | part_own | any_eye
    report["conformMostAt"] = [round(float(x)) for x in placed[int(np.argmax(far))]]
    return placed, shaped, locked, rides, mirror, plain


def ride_bones(rig, before, rides):
    """Eye and lid bones turned with their eye's ride (head, tail and roll), so the lids still pivot on the
    eye's corner line; `before` {bone: (head, tail, z axis)} as they were before the conform."""
    with k9.edit_bones(rig) as bones:
        for name, (h, t, z) in before.items():
            m = rides["eye." + name[-1]]
            bones[name].head, bones[name].tail = Vector(fit.apply(m, h[None])[0]), Vector(fit.apply(m, t[None])[0])
            bones[name].align_roll(Vector(m[:3, :3] @ z))


def eye_bones(rig):
    names = [f"{b}.{s}" for b in ("eye", "eyelid.upper", "eyelid.lower") for s in ("L", "R")]
    return {n: (np.array(rig.data.bones[n].head_local), np.array(rig.data.bones[n].tail_local),
                np.array(rig.data.bones[n].matrix_local.to_3x3().col[2])) for n in names}


# ---- 5. measures -------------------------------------------------------------------------------------

def count_crossings(body):
    out = {"rest": crossings_v2(md.evaluated(body))}
    for kb in body.data.shape_keys.key_blocks[1:]:
        kb.value = 1.0
        mesh = md.evaluated(body)
        hits = crossings_v2(mesh)
        bpy.data.meshes.remove(mesh)
        kb.value = 0.0
        if hits:
            out[kb.name] = hits
    return out


def face_gates(body, rig, slots):
    """make_base_v2.face_gates on the fitted dog: blink, eye turn, mouth open 25 deg with the tongue out at rest
    and at the short and long muzzle and full flews."""
    fr.crossings = crossings_v2                 # an ear on the cheek is allowed here as in the dog's own gate
    fr.JAW_OPEN_DEG = abs(fr.JAW_OPEN_DEG) * fr.jaw_sign(rig, body)
    for clear in fr.BLINK_CLEAR_MM:
        fr.set_blink(rig, body, fr.BLINK_BELOW, clear)
        fr.pose(rig, {**fr.blink_turns("L"), **fr.blink_turns("R")})
        blink_hits = crossings_v2(fr.evaluated(body))
        fr.pose(rig, {})
        if not blink_hits:
            break
    gap = fr.blink_gap(body, rig, slots)
    mouth, closed, tongue = fr.mouth_open_gate(body, rig, cv.PIECES, [None, "fit.muzzle-length.min", "fit.muzzle-length.max", "fit.flews.max"])
    return {"blinkGapMm": round(gap, 3), "blinkCrossings": blink_hits, "eyeTurnHits": fr.eye_turn_hits(body, rig, cv.PIECES),
            "mouthOpenCrossings": mouth, "mouthOpenClosed": closed, "tongueOutsideSkin": tongue}


def face_problems(face):
    out = []
    if face["blinkGapMm"] > 0.1 or face["blinkCrossings"]:
        out.append(f"blink gap {face['blinkGapMm']} mm, {face['blinkCrossings']} crossings")
    if face["eyeTurnHits"]:
        out.append(f"eye turn {face['eyeTurnHits']} hits")
    if any(face["mouthOpenCrossings"].values()) or not face["mouthOpenClosed"]:
        out.append(f"mouth open {face['mouthOpenCrossings']}")
    return out


# ---- photo landmarks ---------------------------------------------------------------------------------

def model_landmarks(body, rig, points):
    """{landmark name: cage vertex indices} of a v2 dog for photo_sheet.py / photo_fit (the names of
    images/<id>/landmarks.json); make_dog.model_landmarks reads the old master's k9_tag, which v2 has not."""
    def group(name):
        vg = body.vertex_groups.get(name)
        return np.nonzero(md.weights(body.data, [vg], (name,)) > 0.5)[0] if vg else np.zeros(0, int)
    pieces = vertex_pieces(body.data)
    middle = np.abs(points[:, 0]) < 1e-3
    head = md.weights(body.data, body.vertex_groups, md.HEAD_BONES) > 0.5
    nose = group("nose")
    out = {"nose": nose[[np.argmin(points[nose, 1])]]}
    for side, sign in (("L", 1), ("R", -1)):
        ring = group(f"socket.ear.{side}")
        ear = np.nonzero((pieces == "ear-parts") & (points[:, 0] * sign > 0))[0]
        far = np.linalg.norm(points[ear] - points[ring].mean(0), axis=1)
        out.update({f"eye.{side}": group(f"eyeball.iris.{side}"), f"ear_tip.{side}": ear[[np.argmax(far)]],
                    f"ear_root_front.{side}": ring[[np.argmin(points[ring, 1])]], f"ear_root_back.{side}": ring[[np.argmax(points[ring, 1])]]})
        for leg in ("front", "hind"):
            paw = np.nonzero(md.weights(body.data, body.vertex_groups, (f"{leg}_paw.{side}",)) > 0.5)[0]
            out[f"paw.{leg}.{side}"] = paw[points[paw, 2] <= np.percentile(points[paw, 2], 25)]
    eyes = points[np.concatenate([out["eye.L"], out["eye.R"]])].mean(0)
    face = np.nonzero(middle & head & (points[:, 1] < eyes[1]) & np.isin(pieces, SKIN + ("face",)))[0]
    out["stop"] = face[[np.argmin(np.abs(points[face, 2] - eyes[2]))]]
    out["chin"] = face[[np.argmin(points[face, 2])]]
    shoulder = rig.data.bones["spine.04"].head_local.y
    back = np.nonzero(middle & (np.abs(points[:, 1] - shoulder) < 0.06 * np.ptp(points[:, 1])))[0]
    out["withers"] = back[[np.argmax(points[back, 2])]]
    ring = group("socket.tail")
    tail = np.nonzero(pieces == "tail-part")[0]
    out["tail_root"], out["tail_tip"] = ring, tail[[np.argmax(np.linalg.norm(points[tail] - points[ring].mean(0), axis=1))]]
    return {name: np.atleast_1d(idx).astype(int) for name, idx in out.items()}


# ---- the build ---------------------------------------------------------------------------------------

def append_target(blend, name, breed):
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = [name]
    target = dst.objects[0]
    coll = bpy.data.collections.new(f"Reference {breed}")
    bpy.context.scene.collection.children.link(coll)
    coll.objects.link(target)
    target.hide_render = True
    return target


def build(breed_id, base_path, out):
    spec = BREEDS[breed_id]
    name = spec["name"]
    report = {"k9": "make-dog-v2", "breed": name, "id": breed_id, "parts": [spec["ear"], spec["tail"]], "ok": False}
    bpy.ops.wm.open_mainfile(filepath=base_path)
    if abs(bpy.context.scene.unit_settings.scale_length - k9.UNIT_SCALE) > 1e-9:
        raise k9.K9Error("the base is not in mm (D-UNITS-1)")
    coll, body, rig = bpy.data.collections["BaseV2"], bpy.data.objects["BaseV2_body"], bpy.data.objects["BaseV2_rig"]
    cage = cv.build_cage()
    target = append_target(os.path.join(DOGBUILD, spec["target"][0]), spec["target"][1], name)
    body, parts = merge_parts(coll, body, rig, cage, spec["ear"], spec["tail"])
    coll.name, body.name, body.data.name, rig.name = name, f"{name}_body", f"{name}_body", f"{name}_rig"
    target.name = f"{name}_target"
    for m in body.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False                    # everything below reads the rest shape
    sym = md.symmetric_target(target, None)
    try:
        tree, tpoints = target_tree(sym)
        _, height = fit_global(body, rig, tree, tpoints, report)
        if STOP == "global":
            return save(report, out)
        eyes_before = eye_bones(rig)
        full_tree, _ = target_tree(sym, skip_own=False)
        placed, shaped, locked, rides, mirror, plain = conform_v2(body, rig, tree, target, parts, height, report, sym, spec["lay"], spec.get("first_out"))
        md.set_basis(body, shaped)
        md.move_joints(rig, body, placed, shaped, {})
        ride_bones(rig, eyes_before, rides)
        # the chains: laid again along each part as it rode (its path is in base coordinates: scale and
        # key mix were applied to the vertices, so the path is re-read from the placed part's ring centres)
        lay_chains(rig, {n: (ids, s, dict(p, path=ring_path(placed, ids, p))) for n, (ids, s, p) in parts.items()}, rides)
        md.symmetrize_rig(rig)
        if STOP == "conform":
            return save(report, out)
        md.part_mask = part_mask_v2
        body.vertex_groups.new(name="k9.plain").add([int(i) for i in np.nonzero(plain)[0]], 1.0, "REPLACE")
        report["base"] = md.fit_base(body, locked, (), mirror)
        report["detail"] = md.add_detail(body, md.tri_tree(sym.data)[0], height, ())
        body.vertex_groups.remove(body.vertex_groups["k9.plain"])
        report["ownParts"] = md.tag_own_parts(body)
        md.symmetrize_keys(body, mirror)
        md.symmetrize_weights(body, mirror)
        for m in body.modifiers:
            if m.type == "ARMATURE":
                m.show_viewport = m.show_render = True
        report["distance"] = md.measure(body, sym, full_tree)
        report["crossings"] = count_crossings(body)
        report["thinnestAt80mm"] = md.thinnest(body, height)
        report["symmetryMm"] = md.surface_asymmetry(body)
        report["triangles"] = 2 * len(body.data.polygons) * 4 ** md.LEVELS
        report["face"] = face_gates(body, rig, cage["lidSlots"])
        report["gates"] = md.gates(report) + face_problems(report["face"])
    finally:
        bpy.data.meshes.remove(sym.data)
    report["ok"] = not report["gates"]
    return save(report, out)


def save(report, out):
    bpy.context.preferences.filepaths.save_version = 0
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    report["blend"] = out
    return report


def ring_path(points, ids, part):
    """A part's path, root to tip, from its rings' centres in `points` (a ring = the vertices sharing one t)."""
    t = part["t"]
    centres = [points[ids[t == v]].mean(0) for v in np.unique(t)]
    return np.array(centres)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("breed", choices=sorted(BREEDS))
    p.add_argument("--base", default=os.path.join(DOGBUILD, "v2", "base_v2.blend"))
    p.add_argument("--out", default=None)
    args = p.parse_args(argv)
    out = args.out or os.path.join(DOGBUILD, "v2", "step4", f"{args.breed}.blend")
    try:
        report = build(args.breed, args.base, out)
    except Exception:
        import traceback
        report = {"k9": "make-dog-v2", "breed": args.breed, "ok": False, "error": traceback.format_exc()}
    print(json.dumps(report, default=float))
    sys.stdout.flush()
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()

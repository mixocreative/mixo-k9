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
  3. conform_v2: the trunk and legs are drawn onto the symmetric target with make_dog.conform. The head is
     never conformed vertex by vertex (D-FIT-2, the face-safe fit): (3a) fit_head lays the whole head by one
     mirror-keeping affine (fit_v2.mirror_affine), faded into the neck by the head bones' weight; (3b) the
     head's outer skin pulls along its normals onto the target and the photo landmarks (face_marks: nose, eyes,
     stop, chin) pull their vertices, and ONE smooth field (fit_v2.smooth_moves) follows those pulls, stiffened
     (FACE_STIFFNESS) until the head does not cross itself; the face's loops (face_structure: lips, nose,
     nostrils, lids, cavity) give no pull and move with the field. Each eye (and EYE_RIGID rings round it) and
     the tongue are laid from the BASE at rest (ride_face), each part rides its socket ring; an upright ear on
     a breed with photos is drawn from the front photos' outline (ear_outline, fit_v2.outline_ear).
  4. make_dog.fit_base and make_dog.add_detail: the face's loops, eyes, shells and parts kept plain (k9.plain,
     fading in over PLAIN_FADE rings), so the target's wrinkles go to the Multires only, never onto a lip or lid;
     then make_dog.tame_keys (part_rider) so every key end is crossing-free.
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
    # Breeds run (D-HEAD-BREEDS): the head and its ears are retopologised from the raw target afterwards (retopo_head.py), so the
    # parts here only carry the body and the photo-fit landmarks: a hanging ear part for all three, the tail laid on the target's.
    "beagle": dict(name="Beagle", ear="ear-drop", tail="tail-saber", target=("prep-mm.blend", "Beagle_target"), lay=("part",)),
    "boxer": dict(name="Boxer", ear="ear-drop", tail="tail-saber", target=("prep-mm.blend", "Boxer_target"), lay=("part",)),
    # the collie's semi-erect ears: the upright part, so the model's ear tip is where the photos' is (photo_ear and the camera solve read it)
    "border-collie": dict(name="Border Collie", ear="ear-erect", tail="tail-plume", target=("prep-mm.blend", "Border Collie_target"),
                          lay=("part.L", "part.R", "part"), first_out=0.012),
    "chihuahua": dict(name="Chihuahua", ear="ear-erect", tail="tail-plume", target=("prep-mm.blend", "Chihuahua_target"),  # D-ALLDOGS-1
                      lay=("part.L", "part.R"), first_out=0.012),
    "cocker-spaniel": dict(name="Cocker Spaniel", ear="ear-drop", tail="tail-saber", target=("prep-mm.blend", "Cocker Spaniel_target"), lay=("part",)),
    "corgi": dict(name="Corgi", ear="ear-erect", tail="tail-bob", target=("prep-mm.blend", "Corgi_target"),
             lay=("part.L", "part.R"), first_out=0.012),
    "dachshund": dict(name="Dachshund", ear="ear-drop", tail="tail-saber", target=("prep-mm.blend", "Dachshund_target"), lay=("part",)),
    "german-shepherd": dict(name="German Shepherd", ear="ear-erect", tail="tail-saber", target=("prep-mm.blend", "German Shepherd_target"),
                       lay=("part.L", "part.R"), first_out=0.012),
    "golden-retriever": dict(name="Golden Retriever", ear="ear-drop", tail="tail-plume", target=("prep-mm.blend", "Golden Retriever_target"), lay=("part",)),
    "pomeranian": dict(name="Pomeranian", ear="ear-erect", tail="tail-plume", target=("prep-mm.blend", "Pomeranian_target"),
                       lay=("part.L", "part.R"), first_out=0.012),
    "pug": dict(name="Pug", ear="ear-button", tail="tail-plume", target=("prep-mm.blend", "Pug_target"), lay=("part",)),
    "shih-tzu": dict(name="Shih Tzu", ear="ear-drop", tail="tail-plume", target=("prep-mm.blend", "Shih Tzu_target"), lay=("part",)),
    "toy-poodle": dict(name="Toy Poodle", ear="ear-drop", tail="tail-plume", target=("prep-mm.blend", "Toy Poodle_target"), lay=("part",)),
    "bernese": dict(name="Bernese", ear="ear-drop", tail="tail-plume", target=("prep-mm.blend", "Bernese_target"), lay=("part",)),
    "great-dane": dict(name="Great Dane", ear="ear-drop", tail="tail-saber", target=("prep-mm.blend", "Great Dane_target"), lay=("part",)),
    "miniature-schnauzer": dict(name="Miniature Schnauzer", ear="ear-button", tail="tail-bob", target=("prep-mm.blend", "Miniature Schnauzer_target"), lay=("part",)),
    "shiba-inu": dict(name="Shiba Inu", ear="ear-erect", tail="tail-plume", target=("prep-mm.blend", "Shiba Inu_target"),
                      lay=("part.L", "part.R"), first_out=0.012),
    "yorkshire-terrier": dict(name="Yorkshire Terrier", ear="ear-erect", tail="tail-plume", target=("prep-mm.blend", "Yorkshire Terrier_target"),
                              lay=("part.L", "part.R"), first_out=0.012),
    # D-ALLDOGS-2: the Maltese's drop ears hang under its coat; the Greyhound's rose ear folds back flat (the button part is the
    # nearest catalogue shape) and its target has no tail tag (a thin tail tucked to the hocks), so its tail part is laid as designed
    "maltese": dict(name="Maltese", ear="ear-drop", tail="tail-plume", target=("prep-mm.blend", "Maltese_target"), lay=("part",)),
    "greyhound": dict(name="Greyhound", ear="ear-button", tail="tail-saber", target=("prep-mm.blend", "Greyhound_target"), lay=()),
}
SKIN = ("trunk", "legs", "head")          # pieces the conform draws onto the target
SHELLS = ("eyeballs", "tongue")
PARTS = ("ear-parts", "tail-part")
ICP_ROUNDS = 8
PAIR_REACH = 0.12                          # of the target's height: a pair further apart is not the same place
STOP = os.environ.get("K9_STOP")            # debugging: "global" or "conform" saves the dog after that step
FACE_STIFFNESS = (0.3, 1, 3, 10, 30, 100, 300, 1000, 3000, 1e4, 1e5)  # smooth_face: tried in turn, the first whose head does not cross itself is kept
FACE_LOOPS = ("mouth.", "nose", "nostril.", "lid.", "eye.", "eyeball.")   # vertex groups of the face's structure (face_structure)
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
    skin = mp.skin_of(body)        # a hanging or folded ear's flap is laid on the base's skin (parts_v2.HUG); without it no hug
    ear = pv.build_part(ear_id, co[cage["sockets"]["ear.L"]], skin=skin)
    tail = pv.build_part(tail_id, co[cage["sockets"]["tail"]], skin=skin)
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


def shape_parts(points, parts, target, height, lay, first_out=None, outline=None):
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
        if ear and outline is not None:
            if name == "part.R":           # the right ear is the left's mirror, slot for slot (mirror_part keeps slot ids)
                left = parts["part.L"][0]
                points[ids] = points[left] * (-1, 1, 1)
                out[name] = "mirror of part.L"
                continue
            new, tip = outline_ring_set(rings, points[sock], cloud, outline, height, first_out * height if first_out else 0.0)
            widths = [round(float(np.ptp(r @ fit.unit(r[0] - r[4]))), 1) for r in new]
        else:
            new, tip = fit.shape_rings(rings, points[ids[-1]], points[sock].mean(0), cloud, least, pv.GROW, first_out=out_mm)
            widths = fit.shape_rings.widths
        for k, ring in enumerate(new):
            points[ids[8 * k:8 * k + 8]] = ring
        if ear:                            # the step-down's two middles, as parts_v2.build_part sets them
            points[ids[8 * count]] = (points[sock[2]] + new[0][1]) / 2
            points[ids[8 * count + 1]] = (points[sock[8]] + new[0][5]) / 2
        points[ids[-1]] = tip
        out[name] = {"laidOnPoints": len(cloud), "ringWidthsMm": widths}
    return out


EAR_RING_HEIGHTS = (0.06, 0.22, 0.4, 0.58, 0.74, 0.86)    # outline_ear: the 6 rings' shares of the socket-to-tip length (the tip
#   vertex at 1: with the last ring at 0.92 the cap's 2 x 2 grid read as a flat top)
EAR_GAIN = 1.7                 # cage thickness over the printed flap's (make_dog.EAR_THICK_GAIN, calibrated on the old French Bulldog)
EAR_REACH = 1.2               # an outlined ear's tip this far past the target's top: the cap's subdivision rounds ~10 % off, and
#   the socket's far edge stands level with the bottom of the target's tagged ear (French Bulldog: tag 39 mm tall)
EAR_CUP = 0.6                  # an outlined ear's edges stand this share of its thickness forward of its middle (the bat ear's conch)
OUTLINE_VIEWS = ("front", "head-front")


def ear_outline(breed_id, lay):
    """(centres, halves) shares of the ear's length at EAR_RING_HEIGHTS, read off the front photos' ear outline
    (ear_shape.ear_profile, both ears, both views, averaged), for a breed whose upright ears are laid (BREEDS
    lay); None when there are no photos or no ear landmarks. Scale-free (pixels over pixels): no camera needed."""
    pf = md.photo_fit
    if "part.L" not in lay or not os.path.exists(os.path.join(pf.PHOTOS, breed_id, "masks.npz")):
        return None
    views, found = pf.load_views(breed_id), []
    for view in OUTLINE_VIEWS:
        v = views.get(view)
        for side in ("L", "R"):
            names = [f"ear_tip.{side}", f"ear_root_front.{side}", f"ear_root_outer.{side}"]
            if v is None or not all(n in v["marks"] for n in names):
                continue
            _, _, _, length, centres, halves = md.ear_shape.ear_profile(v["mask"], *(v["marks"][n] for n in names), EAR_RING_HEIGHTS)
            if halves.min() > 0:
                found.append((centres / length, halves / length))
    if not found:
        return None
    centres, halves = np.mean(found, 0)
    # never narrower toward the root than above it: the outline's root line cuts the band it is read in (the
    # photo's lowest rows read half the ear, the old pipeline's "pinched base" debt); a bat ear is widest there
    return centres, np.maximum.accumulate(halves[::-1])[::-1]


def outline_ring_set(rings, sock, cloud, outline, height, out_mm):
    """The left ear's rings from the photo outline (fit_v2.outline_ear): its length and lean to the target ear's
    farthest point, its facing from the target ear's thinnest axis (the opening forward), its thickness the
    print rule's (root EAR_ROOT_MIN, flap EAR_FLAP_MIN at an 80 mm print) times EAR_GAIN. Returns (rings, tip).
    The ear starts `out_mm` past the socket ring's far edge along the ear: the socket sits on the skull's side,
    nearly along the ear, and rings started at its centre cut through it (330 crossings, French Bulldog)."""
    centre = sock.mean(0)
    tip = cloud[np.argmax(cloud[:, 2])]         # an upright ear's tip is its top (the farthest point from a low socket was its outer edge)
    a = fit.unit(tip - centre)
    # the tip stays the target's (the photos' ear height); the target ear's own root and lean measured off its tagged
    # cloud splayed the ear 45 deg and stood it 40 % short (the tag starts well above the skull)
    start = centre + a * ((sock - centre) @ a).max() + a * out_mm
    tip = start + EAR_REACH * (tip - start)
    _, _, vt = np.linalg.svd(cloud - cloud.mean(0))
    back = vt[2] * (np.sign(vt[2][1]) or 1.0)
    least = height / md.PRINT_HEIGHT * EAR_GAIN * np.r_[md.EAR_ROOT_MIN, np.full(len(rings) - 1, md.EAR_FLAP_MIN)]
    centres, halves = outline
    # drawn make_dog.EAR_WIDTH_GAIN wider: an 8-ring subdivides to ~0.9 of its width
    return fit.outline_ear(rings, start, tip, back, 1, EAR_RING_HEIGHTS, centres, md.EAR_WIDTH_GAIN * halves, least, EAR_CUP * least)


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


def conform_v2(body, rig, sym, target, parts, height, report, sym_target, lay, breed_id, rest, first_out=None):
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
    inward = (pieces == "face") & ~any_eye & looks_inward(mesh, placed, height)     # cavity, inner lips, nostrils
    structure = face_structure(body, inward | any_eye)
    head_all = np.isin(pieces, ("head", "face"))
    # the head is conformed whole (smooth_face below), so the per-vertex conform leaves it where it is
    locked = np.nonzero(head_all | np.isin(pieces, SHELLS) | part_own)[0]
    mirror = md.mirror_map(placed, 0.05)
    legs, cut = md.split_legs(body, target, height)
    report["legsApart"] = bool(legs)
    placed = md.symmetrize(md.move_legs(placed, legs, cut), mirror)
    head = (md.weights(mesh, body.vertex_groups, md.HEAD_BONES) > 0.5) & ~part_own
    shaped = md.conform(body, placed, sym, locked, legs, head, 0.08 * height)
    # 3a: the whole head (skull, face, eyes, tongue) by one mirror-keeping affine, faded into the neck by the
    # head bones' weight: the global fit sizes the body, and the French Bulldog's head stayed half its target's
    head_m, share = fit_head(body, sym, sym_target, height, report)
    moved = placed + share[:, None] * (fit.apply(head_m, placed) - placed)
    # 3b: the head's own pull: each outer head and face vertex along its normal to the target (make_dog.normal_place),
    # the data the smooth field follows; the face's structure (lips, nose, lids, cavity) gives none
    normals = vertex_normals(body, moved)
    reach = 0.08 * height
    pull = np.zeros_like(placed)
    data = head_all & ~structure
    for i in np.nonzero(data)[0]:
        pull[i] = md.normal_place(sym, moved[i], normals[i], reach) - moved[i]
    hit = data & (np.linalg.norm(pull, axis=1) > 0)
    weight = hit.astype(float)
    for i, move in face_marks(body, rig, moved, breed_id, height, report).items():
        pull[i], weight[i] = move, MARK_WEIGHT
    tongue = pieces == "tongue"
    cavity = np.nonzero(inward & (placed[:, 2] < placed[tongue, 2].max() + 5.0) &
                        (np.abs(placed[:, 1] - placed[tongue, 1].mean()) < np.ptp(placed[tongue, 1])))[0]
    solve_free = head_all | np.isin(pieces, ("ear-parts",))      # the ears and eyes ride their rings afterwards
    shaped = np.where(head_all[:, None] | part_own[:, None], moved, shaped)   # the trunk as conformed, the head as moved
    base_moves = np.where(solve_free[:, None], pull, shaped - moved)
    for stiffness in FACE_STIFFNESS:
        u = fit.smooth_moves(base_moves, solve_free, weight, edges, stiffness)
        trial = shaped.copy()
        trial[solve_free] = moved[solve_free] + u[solve_free]
        rides = ride_face(trial, placed, rest, units, parts, edges, tongue, cavity)
        trial = md.symmetrize(trial, mirror)
        hits = head_crossings(body, trial, placed)
        if not hits:
            break
    shaped = trial
    report["faceFit"] = {"stiffness": stiffness, "headCrossings": hits, "pulledVertices": int(hit.sum()),
                         "pullMm": md.stats(np.linalg.norm(pull[hit], axis=1))}
    report["partsShaped"] = shape_parts(shaped, parts, sym_target, height, lay, first_out, ear_outline(breed_id, lay))
    report["earsOut"] = hang_ears(shaped, parts, sym, height, lay)
    shaped = md.symmetrize(shaped, mirror)
    far = np.linalg.norm(shaped - placed, axis=1)
    report["conformMovedMm"] = md.stats(far)
    # kept as placed by fit_base and left smooth by the Multires: the eyes, shells, parts and the face's loops
    # (fit_base moving each lip out by its own miss, or the detail laying each on its own wrinkle, tore them again)
    kept = np.isin(pieces, SHELLS) | part_own | structure
    for s, unit in units.items():
        kept |= grow(unit, edges, EYE_RIGID)
    # the Multires detail fades in over PLAIN_FADE rings round them: cut off at one ring, the face's detail
    # (capped at make_dog.REACH) stood as a step at the edge of the lips' plain skin
    plain = kept.astype(float)
    for k in range(1, len(PLAIN_FADE) + 1):
        ring = grow(kept, edges, k) & (plain == 0) & head_all
        plain[ring] = PLAIN_FADE[k - 1]
    report["conformMostAt"] = [round(float(x)) for x in placed[int(np.argmax(far))]]
    return placed, moved, shaped, np.nonzero(kept)[0], rides, mirror, plain, head_m


EYE_RIGID = 2                              # edge rings of skin round each eye that ride with it (ride_face)
PLAIN_FADE = (0.75, 0.5, 0.25)             # k9.plain on the rings round the kept face loops: the detail fades in
FACE_MARKS = ("nose", "eye.L", "eye.R", "stop", "chin")      # photo landmarks the face's smooth field is pinned to
CAMERA_MARKS = ("nose", "eye.L", "eye.R", "stop", "chin", "withers", "tail_root", "paw.front.L", "paw.front.R",
                "paw.hind.L", "paw.hind.R")                 # what a view's camera is solved on: not the ears (the catalogue's, not yet laid)
CAMERA_MISS = 0.02                         # of the height: a view whose camera leaves the dog's landmarks further off is not used
MARK_WEIGHT = 5.0                          # a landmark vertex's pull on the smooth field, against 1 for a target hit
HEAD_ICP = 8                              # fit_head: rounds of pairing and solving
HEAD_RIDGE = 0.02                          # fit_head: pull of the affine toward no change (fit_v2.mirror_affine)


def fit_head(body, tree, target, height, report):
    """Step 3a: (4x4, share (n,)) the mirror-keeping affine (fit_v2.mirror_affine) that best lays the dog's smooth
    head (skin held over 0.95 by the head bones) on the target's head, ICP rounds paired both ways; share is each
    cage vertex's head-bone weight (1 on the head, fading over the neck), how much of the affine it takes.
    The target's head is what lies beyond the plane where the dog's head weight is a half (its normal toward the
    head): pairing target to dog without it drew the head onto the neck.
    Trap: the pairs are made on the smooth surface (an affine map commutes with the subdivision), not on the
    cage, which stands outside it: fitted by its cage the head came out a subdivision's shrink too small."""
    mesh = md.evaluated(body)
    sp = md.ph.coords(mesh).astype(float)
    sn = md.ph.coords(mesh, "normal").astype(float)
    hs = np.clip(md.weights(mesh, body.vertex_groups, md.HEAD_BONES), 0, 1)
    skin = np.isin(vertex_pieces(mesh), ("head", "face"))
    bpy.data.meshes.remove(mesh)
    share = np.clip(md.weights(body.data, body.vertex_groups, md.HEAD_BONES), 0, 1)
    dog = np.nonzero((hs > 0.95) & skin)[0]
    neck = sp[(hs > 0.3) & (hs < 0.7)].mean(0)
    way = fit.unit(sp[dog].mean(0) - neck)
    tp = md.ph.coords(target.data).astype(float)
    tp = tp[md.weights(target.data, target.vertex_groups, ("region.ear-own", "region.tail-own")) < 0.5]   # its ears are the dog's parts
    middle = sp[dog].mean(0)
    reach = 1.3 * np.linalg.norm(sp[dog] - middle, axis=1).max()
    # and within reach of the dog's head: beyond the neck plane alone the Labrador's chest paired with its head
    # and moved it 39 mm
    goal = tp[((tp - neck) @ way > 0) & (np.linalg.norm(tp - middle, axis=1) < reach)]
    goal = goal[:: max(1, len(goal) // 4000)]
    m, src = np.eye(4), []
    for _ in range(HEAD_ICP):
        now = fit.apply(m, sp[dog])
        src, dst = [], []
        for p, q, nrm in zip(sp[dog], now, sn[dog]):
            hit = tree.find_nearest(tuple(q))
            if hit[0] is not None and hit[3] < PAIR_REACH * height and hit[1].dot(Vector(nrm)) > FACING:
                src.append(p)
                dst.append(np.array(hit[0]))
        kd = kdtree.KDTree(len(dog))
        for j, q in enumerate(now):
            kd.insert(q, j)
        kd.balance()
        for g in goal:
            _, j, dist = kd.find(g)
            if dist < PAIR_REACH * height:
                src.append(sp[dog[j]])
                dst.append(g)
        m = fit.mirror_affine(np.array(src), np.array(dst), HEAD_RIDGE)
    after = fit.apply(m, sp[dog])
    report["headAffine"] = {"matrix": np.round(m[:3], 3).tolist(), "pairs": len(src),
                            "missMm": md.stats(np.array([tree.find_nearest(tuple(q))[3] for q in after]))}
    return m, share


def face_marks(body, rig, points, breed_id, height, report):
    """{cage vertex: move (3,)} pinning the face to the photos (D-FIT-2): each view's camera solved on the dog's
    landmarks (CAMERA_MARKS, make_dog_v2.model_landmarks on the smoothed cage), FACE_MARKS triangulated through
    them (photo_fit.triangulate: symmetric, seen in 2+ views), and each mark's move given to its vertices: the
    nose to the whole nose pad, an eye to its lids and the ring round them (the eye then rides that ring).
    Why: the target's face is a blob with a closed mouth and no eye; its nose, chin and eyes are where the photos say.
    A mark that would move more than the head's conform reach (0.08 x height) is dropped as a misplaced camera."""
    pf = md.photo_fit
    views = pf.load_views(breed_id) if os.path.exists(os.path.join(pf.PHOTOS, breed_id, "masks.npz")) else {}
    edges = np.array([e.vertices[:] for e in body.data.edges])
    proxy = pf.smoothed(points, md.neighbours_mean(edges, len(points)))
    ids = model_landmarks(body, rig, points)
    model = {n: proxy[i].mean(0) for n, i in ids.items()}
    seen = {}
    for view, v in views.items():
        marks = {n: m for n, m in v["marks"].items() if n in CAMERA_MARKS and n in model}
        if len(marks) >= 4:
            cam = pf.solve_camera(view, marks, model)
            names = list(marks)
            miss = np.linalg.norm(pf.project(cam, np.array([model[n] for n in names])) - np.array([marks[n] for n in names]), axis=1).mean() / cam[1]
            report.setdefault("faceCamerasMm", {})[view] = round(float(miss), 1)
            if miss < CAMERA_MISS * height:
                seen[view] = {"cam": cam}
    placed = pf.triangulate({k: views[k] for k in seen}, seen, FACE_MARKS) if seen else {}
    if "eye.L" in placed:                  # triangulate evens .L with its mirrored .R but leaves .R as seen
        placed["eye.R"] = placed["eye.L"] * (-1, 1, 1)
    units = eye_units(body)
    out, said = {}, {}
    for name, at in placed.items():
        move = at - model[name]
        said[name] = round(float(np.linalg.norm(move)), 1)
        if np.linalg.norm(move) > 0.08 * height:
            said[name] = f"dropped: {said[name]} mm"
            continue
        if name == "nose":
            verts = np.nonzero(md.weights(body.data, body.vertex_groups, ("nose", "nostril.")) > 0.5)[0]
        elif name.startswith("eye."):
            verts = np.concatenate([np.nonzero(units[name[-1]])[0], neighbours(edges, units[name[-1]])])
        else:
            verts = ids[name]
        for i in verts:
            out[int(i)] = move
    report["faceMarksMm"] = said
    return out


def turn_head_bones(rig, m):
    """The head's bones (make_dog.HEAD_BONES: head, snout, jaw, tongue, eyes, lids) through the head affine, so a
    pivot stays where its skin went (the eyes' and lids' are laid again by ride_bones)."""
    with k9.edit_bones(rig) as bones:
        for b in bones:
            if b.name.startswith(md.HEAD_BONES):
                roll = b.roll
                b.head, b.tail = Vector(fit.apply(m, np.array(b.head)[None])[0]), Vector(fit.apply(m, np.array(b.tail)[None])[0])
                b.roll = roll


def vertex_normals(body, points):
    """(n, 3) the cage's vertex normals with its vertices at `points` (the mesh is left there)."""
    mesh = body.data
    mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
    mesh.update()
    out = np.empty(len(points) * 3)
    mesh.vertex_normals.foreach_get("vector", out)
    return out.reshape(-1, 3)


def face_structure(body, extra):
    """(n,) True on the face's loops that must move whole (D-FIT-2): lips (mouth.*), nose pad and nostrils,
    lids and eyes, plus `extra` (the inward face: cavity, inner lips; the eye units); and one edge ring round
    the lips and nose, whose outer skin is a lip's other wall."""
    mesh = body.data
    groups = [g for g in body.vertex_groups if g.name.startswith(FACE_LOOPS)]
    core = (md.weights(mesh, groups, FACE_LOOPS) > 0.5) | extra
    edges = np.array([e.vertices[:] for e in mesh.edges])
    ring = np.zeros(len(core), bool)
    ring[edges[core[edges].any(1)].ravel()] = True
    pieces = vertex_pieces(mesh)
    return core | (ring & (pieces == "face"))


def ride_face(points, placed, rest, units, parts, edges, tongue, cavity):
    """In place on `points`: the tongue rides the mouth's cavity (rigidly, then its smooth moves), each eye unit
    its ring, each part (and its socket ring) its socket ring, rigidly (fit_v2.similarity). The tongue and eyes
    are laid from `rest` (the base before the fit), the parts from `placed`. Returns {name: 4x4} each ride."""
    # the tongue follows the cavity's own (smooth) moves: rigid on the cavity, it stood out of a muzzle the
    # face's field had shortened (French Bulldog: 315 tongue vertices outside the skin with the mouth open)
    # Both from the BASE at rest (`rest`), not from the dog after the key mix: the fit keys bend the lids and
    # the cavity (skull width, muzzle length and depth at once: blink gap 1.37 mm and 359 tongue vertices
    # outside the skin on the French Bulldog before any conform), and the base's own lids and tongue pass.
    sim = fit.similarity(rest[cavity], points[cavity])
    laid = fit.apply(sim, rest[cavity])
    points[tongue] = fit.apply(sim, rest[tongue]) + fit.follow(laid, points[cavity] - laid, fit.apply(sim, rest[tongue]))
    rides = {"tongue": sim}
    for s, unit in units.items():
        # the eye and EYE_RIGID rings of skin round it ride whole: the lids' subdivided margins are shaped by the
        # skin round them too, and bent with the face they no longer met (blink gap 1.46 mm, French Bulldog)
        zone = grow(unit, edges, EYE_RIGID)
        ring = neighbours(edges, zone)
        rides[f"eye.{s}"] = fit.similarity(rest[ring], points[ring])
        points[zone] = fit.apply(rides[f"eye.{s}"], rest[zone])
    for name, (ids, sock, _) in parts.items():
        # the socket ring rides with its part, whole: conformed one by one its 12 vertices bent, and the
        # step-down band between it and the part's first ring folded (Labrador drop ear, 244 pairs)
        rides[name] = fit.similarity(placed[sock], points[sock])
        points[ids] = fit.apply(rides[name], placed[ids])
        points[sock] = fit.apply(rides[name], placed[sock])
    return rides


def grow(mask, edges, rings):
    """`mask` and the `rings` edge rings round it."""
    mask = np.asarray(mask, bool).copy()
    for _ in range(rings):
        mask[edges[mask[edges].any(1)].ravel()] = True
    return mask


def head_crossings(body, points, placed):
    """Crossings among the head's and face's own skin of the smooth dog with its cage at `points` (eyeballs,
    tongue and parts left out: they have their own gates). The Basis is put back at `placed` after."""
    md.set_basis(body, points)
    mesh = md.evaluated(body)
    co = [v.co.copy() for v in mesh.vertices]
    tris, piece = fr.tris_of(mesh, cv.PIECES)
    bpy.data.meshes.remove(mesh)
    md.set_basis(body, placed)
    tree = BVHTree.FromPolygons(co, tris)
    return sum(1 for a, b in tree.overlap(tree) if a < b and not set(tris[a]) & set(tris[b])
               and piece[a] in ("head", "face") and piece[b] in ("head", "face"))


def ride_bones(rig, before, rides):
    """Eye and lid bones turned with their eye's ride, the tongue's with the tongue's (head, tail and roll), so the
    lids still pivot on the eye's corner line and the tongue curls about its own skin; `before` {bone: (head,
    tail, z axis)} as they were in the base (ridden_bones), the rides laid from there too (ride_face)."""
    with k9.edit_bones(rig) as bones:
        for name, (h, t, z) in before.items():
            m = rides["tongue" if name.startswith("tongue.") else "eye." + name[-1]]
            bones[name].head, bones[name].tail = Vector(fit.apply(m, h[None])[0]), Vector(fit.apply(m, t[None])[0])
            bones[name].align_roll(Vector(m[:3, :3] @ z))


def ridden_bones(rig):
    """{bone: (head, tail, z axis)} of the bones that ride with the eyes and the tongue (ride_bones)."""
    names = [f"{b}.{s}" for b in ("eye", "eyelid.upper", "eyelid.lower") for s in ("L", "R")]
    names += [b.name for b in rig.data.bones if b.name.startswith("tongue.")]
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
        rest = key_coords(body.data.shape_keys.key_blocks[0], len(body.data.vertices))   # the base's eyes and tongue (ride_face)
        eyes_before = ridden_bones(rig)
        _, height = fit_global(body, rig, tree, tpoints, report)
        if STOP == "global":
            return save(report, out)
        full_tree, _ = target_tree(sym, skip_own=False)
        placed, moved, shaped, locked, rides, mirror, plain, head_m = conform_v2(body, rig, tree, target, parts, height, report, sym, spec["lay"], breed_id, rest, spec.get("first_out"))
        md.set_basis(body, shaped)
        turn_head_bones(rig, head_m)                   # the jaw's and tongue's pivots go where the affine took their skin
        md.move_joints(rig, body, moved, shaped, {})
        ride_bones(rig, eyes_before, rides)
        # the chains: laid again along each part as it rode (its path is in base coordinates: scale and
        # key mix were applied to the vertices, so the path is re-read from the placed part's ring centres)
        # the chains: laid along each part as it now stands (an ear drawn from its outline is not the catalogue's)
        lay_chains(rig, {n: (ids, s, dict(p, path=ring_path(shaped, ids, p))) for n, (ids, s, p) in parts.items()})
        md.symmetrize_rig(rig)
        if STOP == "conform":
            return save(report, out)
        md.part_mask = part_mask_v2
        group = body.vertex_groups.new(name="k9.plain")
        for i in np.nonzero(plain)[0]:
            group.add([int(i)], float(plain[i]), "REPLACE")
        report["base"] = md.fit_base(body, locked, (), mirror)
        report["detail"] = md.add_detail(body, md.tri_tree(sym.data)[0], height, ())
        body.vertex_groups.remove(body.vertex_groups["k9.plain"])
        report["ownParts"] = md.tag_own_parts(body)
        # every key end crossing-free (make_dog.tame_keys: the key's move halved round each crossing, round after
        # round), a part carried on its socket ring's mean move (part_rider) so it never stays behind its head
        report["keysTamed"], report["keysLeft"] = md.tame_keys(body, part_rider(parts), mirror)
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


def part_rider(parts):
    """ride(rest, at) -> at for make_dog.tame_keys: each part's vertices carried by its socket ring's mean move
    (make_dog.rider's rule for the v2 parts dict {name: (ids, socket ids, part)})."""
    def ride(rest, at):
        at = at.copy()
        for ids, sock, _ in parts.values():
            at[ids] = rest[ids] + (at[sock] - rest[sock]).mean(0)
        return at
    return ride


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

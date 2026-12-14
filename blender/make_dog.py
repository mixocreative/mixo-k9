"""
MAKE DOG - turns a breed in dogs.blend into THE DOG MODEL a person edits: one low-poly all-quad mesh
in the master's anatomical loop layout (1,918 quads; rings round legs, neck, body, eyes, ears), shaped
to that breed, with a Multires modifier (2 levels) that carries the fine shape, then Armature
(DECISIONS D-MODEL-1). No handle, no second surface: `<Breed>_body` IS the dog, and its subdivided
form is what is exported.

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python blender/make_dog.py --
  B "French Bulldog" [--force] [--no-export] [--blend other.blend]
  B --ready                      every breed whose 8 photos exist and which is not built yet

Inputs, all in dogs.blend:
  <Breed>_body     the master loop layout fitted to the breed (make_breed.py) with Subdivision, weights,
                   the 15 fit sliders (30 keys), marking regions and colours. THIS MESH BECOMES THE DOG.
  <Breed>_target   in the hidden collection "Reference <Breed>" ("Reference" for the Labrador): the
                   breed's generated surface (reference/<id>_hunyuan.glb, made from side.png), one shell,
                   coat melted, 90,000 triangles. The shape to match for the BODY. Never exported.
  placeholder/cage_parts.json   the ear and tail of the master layout (which vertices are which ring) and,
                   per breed, an ear, a tail and their bone chains reshaped from the photos (TEMPLATES).
What it does:
  1. Ears and tail: a breed with a template wears it, placed on its own ear root ring and tail root by a
     best-fit move-turn-scale. They are kept OUT of the conform: the generated surface welds many ears to
     the cheek and tails to the body, and a cupped flap pulled onto a bat ear goes through itself.
  2. Conform: every other vertex is drawn to the nearest target skin that faces its way, the pulls
     evened over neighbours (many times at first, then fewer) so loops stay loops. Then the ear and tail
     ride along with the ring they grow from.
  3. HEAD_FIXES: per breed, the head is corrected to the PHOTOS where the generated surface disagrees
     (blender/reference/images/<id>/). The photos are the truth for the head; the target only for the body.
  4. Joints follow the skin they move (each bone by the mean move of its own weighted vertices); the
     ear and tail chains are laid along the template's.
  5. fit_base: the low-poly vertices are moved out until the SMOOTH surface lies on the target (a little,
     never more than OUT_MOST of an edge: more grows spikes). Every fit key keeps its move from rest.
  6. Multires (LEVELS) in the Subdivision's place, its top level reshaped onto the target. Ears, tail and
     corrected head get none of the target's detail (it is the shape the photos overrule). A detail move
     is capped and evened (spikes on paws and nose came from a nearest place on the wrong skin), and
     taken out wherever the dog crosses itself. Then Armature.
  7. Tags region.ear-own.L/.R and region.tail-own from the chains' weight; measures, counts crossings at
     rest and at every slider end, saves, Checks, exports, writes breed.json (no default parts: the dog
     wears its own ears and tail).
It prints one JSON line. Whether the dog LOOKS like its photos is read in reference/raw_vs_result.jpg
(render_raw_vs_result.py); silhouette overlap per photo is reference/silhouette_iou.py.

Traps:
  - Hand edits: move the low-poly vertices freely, on Basis (the Multires detail rides along). Adding
    or removing geometry throws the Multires detail away where it happens and breaks the fit keys'
    vertex order. A built dog is refused unless --force, which conforms it AGAIN from its current shape
    (hand edits are lost where the target disagrees).
  - The generated dogs are not mirror images (a leg back, a head turned), so the shaped mesh is not
    either, though its topology still is. X-mirror editing moves two sides that differ a little.
  - 1,918 quads x 16 is 61,376 triangles: about 4 mm between exported vertices on a mid-size dog.
  - Never run two of these at once on one file: both save it.
"""

import datetime
import importlib.util
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cage = load("make_labrador_cage", os.path.join(HERE, "placeholder", "make_labrador_cage.py"))
photo_fit = load("photo_fit", os.path.join(HERE, "photo_fit.py"))
marks = load("breed_landmarks", os.path.join(HERE, "breed_landmarks.py"))
ear_shape = load("ear_shape", os.path.join(HERE, "ear_shape.py"))
ph, k9 = cage.ph, cage.k9
PARTS = os.path.join(HERE, "placeholder", "cage_parts.json")
PHOTOS = os.path.join(HERE, "reference", "images")
VIEWS = ("side", "front", "rear", "top", "front-34", "rear-34", "head-front", "head-34")

TARGET = "_target"           # the target surface's object name is <Breed> + this
LEVELS = 2                   # Multires: 16 x the quads are exported
CONFORM = (12, 12, 8, 8, 6, 6, 4, 4, 3, 3, 2, 2, 1, 1, 1, 0, 0, 0)   # one conform step per entry: how many times its pulls are evened
STEP = 0.7                   # of each evened pull that is taken
OUT_MOST = 0.3               # of a vertex's edge length: the furthest fit_base moves it out
OPEN_ROUNDS = 30             # rounds fit_base evens the base where the smooth surface crosses itself (12 left a placed eye's lower lid folded: Frenchie 74 vertices)
TAME_REACH = 4              # of the mean edge: how far round a crossing a fit key's move is halved
PAW_IN = 1.5                 # mm: the deepest a paw's detail may cut in (between the toes)
CLAW_BLUNT = 8               # rounds each claw ring is evened into its toe (even_paws)
PAW_EVEN = 10               # rounds the paws' detail moves are evened before the crossing take-out
REACH = 0.012                # of the dog's height: the furthest a detail point may leave the smooth surface (a wrinkle is ~1 %)
SPIKE = 3.0                  # a detail move this many times its neighbours' mean move is a spike: evened away
RESHAPES = 4
CROSSING_ROUNDS = 30         # times the places where the detail crosses itself are evened out before giving up
MM = 1.0                     # mm per file unit: the file is in mm at true size (D-UNITS-1; to_mm.py converts an old one)
EAR_TAIL = ("ear.", "tail.")
HEAD_BONES = ("head", "snout", "jaw", "eye.", "eyelid.", "tongue.")

# The head, corrected to the photos (step 3): {breed id: [(what, centre, radius, move)]}, the centre
# and move in metres in the dog's frame (X left-right, -Y nose, Z up), radius the soft falloff. Written
# from the photos of that breed, one line each, with the reason. Empty for a breed whose head the
# generated surface already matches.
HEAD_FIXES = {}
# The eyes, measured on the breed's photos (step 3): where the generated surface has a blob, the
# master's eye (lids, eyeball, the dark of the eye) is set where the photos put it. Side photo, as shares
# of the dog's height there: "behind" and "above" the nose tip, the eye's "width" corner to corner;
# head-front photo: the eye's centre "out" from the middle line as a share of the skull's half width at
# eye height. {breed id: {...}}. A breed not listed keeps its eye where the conform leaves it.
EYES = {
    "labrador": {"behind": 0.1408, "above": 0.0452, "width": 0.0382, "out": 0.56},   # side.png: nose tip (188, 220), eye (298, 185), 30 px wide, dog 785 px tall; head-front.png: eyes at 292 and 478 of 768, skull 218..548
    "french-bulldog": {"behind": 0.085, "above": 0.025, "width": 0.032, "out": 0.62},  # side.png: nose (218, 262), eye (292, 240), 28 px, dog 870 px tall (ear tips 45 to feet 915)
    "dachshund": {"behind": 0.222, "above": 0.114, "width": 0.032, "out": 0.55},       # side.png: nose (140, 318), eye (292, 240), 22 px, dog 685 px tall (crown 175 to feet 860)
    "pug": {"behind": 0.104, "above": 0.058, "width": 0.037, "out": 0.65},             # side.png: nose (200, 255), eye (290, 205), 32 px, dog 865 px tall (crown 95 to feet 960)
    "german-shepherd": {"behind": 0.142, "above": 0.075, "width": 0.022, "out": 0.6},  # side.png: nose (123, 278), eye (252, 210), 20 px, dog 910 px tall (ear tips 40 to feet 950)
    "pomeranian": {"behind": 0.117, "above": 0.018, "width": 0.031, "out": 0.62},      # side.png: nose (248, 248), eye (352, 232), 28 px, dog 890 px tall (coat 40 to feet 930)
}
LIFT = 3.0                  # mm: a laid ear row or an eye that crosses the head is lifted this far per round
EYE_DEPTH = 0.5             # the carve's depth, of the shape below: deeper folded the lid under the head keys
EYE_SHAPE = 0.5             # the eye's fissure, high over wide (an almond)
SINK = 0.0                   # of the eye's width: how far the eye form's ring is set below the face
# Where a breed's ears and tail come from, if not its template (cage_parts.json). "target": the master
# layout's own ear or tail conformed onto the generated surface like the rest, for a breed whose
# generated ears or tail already match its photos better than the template does. Reason per line.
PART_SOURCE = {
    "labrador": {"ear": "target", "tail": "target"},   # photos: soft drop ear lying on the cheek, long otter tail; the template's ear stood off the head and its tail was short
}
# Breeds whose upright ears are rebuilt from the front photos' ear outline and the target's depth and cup
# (shape_ears, ear_shape.py; D-EAR-2). The whole-shape fit before it kept the template's narrow tube (an
# antler, 2026-12-14); laying rings onto the target ear crossed the ear over itself.
EAR_FROM_PHOTOS = {"french-bulldog"}
EAR_VIEWS = ("front", "head-front")                           # the front views: they show the ear's width
EAR_HEIGHTS = np.array([0.04, 0.25, 0.5, 0.75, 0.93])          # rows 1-5 along root line (0) to tip (1): bunched to the root, the last one short of the tip (its cap rounds it)
EAR_WIDTH_GAIN = 1.1                                          # an 8-ring ellipse subdivides to ~0.9 of its width and thickness (B-spline limit of a regular ring)
EAR_THICK_GAIN = 1.7                                          # cage thickness / measured thickness of a built (cupped) ring, French Bulldog 2026-12-15: 12.5 mm cage read 1.67 mm at 80 mm (7.6 mm)
EAR_CUP_MOST = 0.8                                            # the cup at most this share of the flap's cage thickness: deeper, the cap's quads fold
# Breeds whose target is photo-faithful (a multi-view run): the photo fit only judges them. Its warps and
# pulls were a fix for a side-photo target; on a good one they drag the head off it (French Bulldog,
# 2026-12-14: head 4 mm mean off the target, a rhino snout, after the head warp).
PHOTO_TARGET = {"french-bulldog"}
HEAD_GLB = os.path.join(HERE, "reference", "{}_head_hunyuan.glb")   # the HEAD AND EAR target, from the close-up photo (reference/align_head.py)


def evaluated(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), preserve_all_data_layers=True, depsgraph=depsgraph)


def tri_tree(mesh):
    points = ph.coords(mesh).astype(float)
    mesh.calc_loop_triangles()
    return BVHTree.FromPolygons([tuple(p) for p in points], [tuple(t.vertices) for t in mesh.loop_triangles]), points


def neighbours_mean(edges, count):
    """A function that replaces each vertex's value(s) by the mean of its edge neighbours'."""
    degree = np.maximum(np.bincount(edges.ravel(), minlength=count), 1).astype(float)

    def mean(values):
        total = np.zeros_like(values)
        np.add.at(total, edges[:, 0], values[edges[:, 1]])
        np.add.at(total, edges[:, 1], values[edges[:, 0]])
        return total / (degree if values.ndim == 1 else degree[:, None])
    return mean


def weights(mesh, groups, prefixes):
    """(n) summed weight of every vertex group whose name starts with one of `prefixes`."""
    wanted = {g.index for g in groups if g.name.startswith(prefixes)}
    out = np.zeros(len(mesh.vertices))
    for v in mesh.vertices:
        out[v.index] = sum(g.weight for g in v.groups if g.group in wanted)
    return out


def top_bone(mesh, groups, bones):
    """Per vertex, the bone that holds it most ('?' for none)."""
    names = [g.name if g.name in bones else None for g in groups]
    return [max(((g.weight, names[g.group]) for g in v.groups if names[g.group]), default=(0, "?"))[1] for v in mesh.vertices]


def photos_ready(breed_id):
    return all(os.path.exists(os.path.join(PHOTOS, breed_id, f"{v}.png")) for v in VIEWS)


def facing_place(tree, point, normal):
    """The nearest place on the target whose skin faces the way `normal` does (a thin ear has two skins
    a few mm apart, and the nearest may be the other side's); `point` itself if none."""
    place, facing, _, far = tree.find_nearest(tuple(point))
    if facing.dot(Vector(normal)) >= 0.2:
        return place
    found = [h for h in (tree.ray_cast(tuple(point), tuple(way * normal), 3 * far + 1.0) for way in (1, -1)) if h[0] is not None and h[1].dot(Vector(normal)) > 0.2]
    return min(found, key=lambda h: h[3])[0] if found else point


# ---- symmetry: every dog is exactly left/right symmetric at rest (owner, 2026-12-14) --------------
# Why not a Mirror modifier: Blender forces Multires to the top of the stack, so a half mesh would
# subdivide with an open seam; and an applied geometry modifier clashes with the fit shape keys. So the
# whole mesh is built symmetric and saved with X-mirror + Topology Mirror on (blender/README.md).

FLIP = np.array([-1.0, 1.0, 1.0])
# Which side of the generated target is the truth, per breed: "L" or "R" when the other side is broken
# (mirrored over), else both sides are used and the dog is the mean of the two. Reason per line.
TARGET_SIDE = {
    "german-shepherd": "R",   # the target stands with its LEFT hind leg back (move_legs cannot follow a leg that is not under the dog)
}


def symmetrize(points, mirror, side=None):
    """Points made exactly mirror-symmetric across X = 0: each vertex and its partner (`mirror`) take the
    mean of themselves and the other mirrored, or, with `side` "L"/"R", the side kept as it is and the
    other made its mirror; a centre-line vertex (its own partner) is put on X = 0. Pure numpy."""
    points = np.asarray(points, float)
    if mirror is None:
        return points
    out = 0.5 * (points + points[mirror] * FLIP)
    if side:
        keep = points[:, 0] > 0 if side == "L" else points[:, 0] < 0
        keep &= mirror != np.arange(len(points))
        out[keep] = points[keep]
        out[mirror[keep]] = points[keep] * FLIP
    centre = mirror == np.arange(len(points))
    out[centre, 0] = 0.0
    return out


def mirror_map(points, tol):
    """Each point's mirror partner across X = 0 by nearest mirrored point; for a surface subdivided from
    a symmetric base (so its partners sit exactly there). Raises if any is further than `tol`."""
    tree = kdtree.KDTree(len(points))
    for i, p in enumerate(points):
        tree.insert(p, i)
    tree.balance()
    found = [tree.find(tuple(p * FLIP)) for p in points]
    worst = max(f[2] for f in found)
    if worst > tol:
        raise k9.K9Error(f"the surface is not symmetric enough to pair (worst {worst:.3f} mm)")
    return np.array([f[1] for f in found], dtype=int)


def symmetric_target(target, side):
    """A temporary object: the target made symmetric. Both sides (the target and its mirror image, two
    overlapping shells: a point is drawn to whichever is nearer, and the symmetrize after the conform
    takes the mean), or one side and its mirror (TARGET_SIDE). The own-ear and own-tail tags go with it,
    L and R swapped on the mirrored copy. Removed after the build, never saved."""
    pts = ph.coords(target.data).astype(float)
    target.data.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in target.data.loop_triangles])
    tags = {name: weights(target.data, target.vertex_groups, (name,)) for name in ("region.ear-own.L", "region.ear-own.R", "region.tail-own")}
    if side:
        keep = (pts[tris].mean(1)[:, 0] > 0) if side == "L" else (pts[tris].mean(1)[:, 0] < 0)
        tris = tris[keep]
    n = len(pts)
    flipped = tris[:, ::-1] + n                                # reversed: a mirror turns the winding inside out
    mesh = bpy.data.meshes.new(target.name + "_sym")
    mesh.from_pydata(np.concatenate([pts, pts * FLIP]).tolist(), [], np.concatenate([tris, flipped]).tolist())
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    swap = {"region.ear-own.L": "region.ear-own.R", "region.ear-own.R": "region.ear-own.L", "region.tail-own": "region.tail-own"}
    for name, w in tags.items():
        group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
        group.add([int(i) for i in np.nonzero(w > 0.5)[0]], 1.0, "REPLACE")
        other = obj.vertex_groups.get(swap[name]) or obj.vertex_groups.new(name=swap[name])
        other.add([int(i) + n for i in np.nonzero(w > 0.5)[0]], 1.0, "REPLACE")
    obj.hide_render = True
    return obj


def with_head(target, glb, rig):
    """A temporary object: the body target with its head (in front of the skull's back, the rig's `head`
    bone's head, and above the throat) replaced by the head target `glb` (reference/align_head.py), whose
    ears are tagged region.ear-own.L/.R here: what stands above the crown off the middle.
    Why: the body target comes from side.png and its face is soft (slit eyes, one ear a spike); the head
    target comes from the close-up photo. Trap: the importer reads glTF numbers as metres and scales them
    into this mm scene (x1000), so the points are scaled back by the unit scale.
    Trap: the ear tag is geometric and fits upright ears (French Bulldog); a drop ear lies below the crown
    and is not found (then the conform simply excludes nothing there)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [o for o in set(bpy.data.objects) - before]
    head = next(o for o in new if o.type == "MESH")
    hp = ph.coords(head.data).astype(float) @ np.array(head.matrix_world)[:3, :3].T * bpy.context.scene.unit_settings.scale_length
    head.data.calc_loop_triangles()
    ht = np.array([t.vertices[:] for t in head.data.loop_triangles])
    for o in new:
        bpy.data.objects.remove(o)
    skull = rig.data.bones["head"].head_local
    # the cut lies half a head behind the skull's base, or the ears (set over the back of the skull) are cut in two
    neck_y, throat_z = skull.y + 0.5 * rig.data.bones["head"].length, skull.z - 0.5 * (rig.data.bones["head"].length + rig.data.bones["neck.02"].length)
    in_head = lambda p: (p[..., 1] < neck_y) & (p[..., 2] > throat_z)
    tp = ph.coords(target.data).astype(float)
    target.data.calc_loop_triangles()
    tt = np.array([t.vertices[:] for t in target.data.loop_triangles])
    tt = tt[~in_head(tp[tt].mean(1))]
    ht = ht[in_head(hp[ht].mean(1))]
    used, ht = np.unique(ht, return_inverse=True)            # only the head's own vertices: the rest of that dog would count in measure()
    hp, ht = hp[used], ht.reshape(-1, 3)
    mesh = bpy.data.meshes.new(target.name + "_withhead")
    mesh.from_pydata(np.concatenate([tp, hp]).tolist(), [], np.concatenate([tt, ht + len(tp)]).tolist())
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    tail = weights(target.data, target.vertex_groups, ("region.tail-own",))
    obj.vertex_groups.new(name="region.tail-own").add([int(i) for i in np.nonzero(tail > 0.5)[0]], 1.0, "REPLACE")
    used = np.arange(len(hp))
    half = np.abs(hp[used, 0]).max()
    crown = hp[used][np.abs(hp[used, 0]) < 0.15 * half, 2].max()
    for side, sign in (("L", 1), ("R", -1)):
        ear = used[(hp[used, 2] > crown - 0.02 * crown) & (sign * hp[used, 0] > 0.25 * half)]
        obj.vertex_groups.new(name=f"region.ear-own.{side}").add([int(i) + len(tp) for i in ear], 1.0, "REPLACE")
    return obj


def model_landmarks(body, rig, parts, points):
    """{landmark name: cage vertex indices}, the names of images/<id>/landmarks.json: what the photo fit
    pulls toward each photo's landmark (the mean of the indices). L/R are the dog's own sides."""
    tags = cage.tags_of(body.data)
    middle = np.abs(points[:, 0]) < 1e-3
    head = weights(body.data, body.vertex_groups, HEAD_BONES) > 0.5
    nose = np.nonzero(tags == cage.NOSE_DARK)[0]
    out = {"nose": nose[[np.argmin(points[nose, 1])]]}
    for side, sign in (("L", 1), ("R", -1)):
        eye = np.nonzero((tags == cage.EYE_DARK) & (points[:, 0] * sign > 0))[0]
        ear = parts.ear if side == "L" else parts.mirror[parts.ear]
        root = parts.root if side == "L" else parts.mirror[parts.root]
        out.update({f"eye.{side}": eye, f"ear_tip.{side}": ear[-1], f"ear_root_front.{side}": root[[np.argmin(points[root, 1])]],
                    f"ear_root_back.{side}": root[[np.argmax(points[root, 1])]]})
        for leg in ("front", "hind"):
            paw = np.nonzero(weights(body.data, body.vertex_groups, (f"{leg}_paw.{side}",)) > 0.5)[0]
            out[f"paw.{leg}.{side}"] = paw[points[paw, 2] <= np.percentile(points[paw, 2], 25)]
    eyes = points[np.concatenate([out["eye.L"], out["eye.R"]])].mean(0)
    face = np.nonzero(middle & head & (points[:, 1] < eyes[1]))[0]
    out["stop"] = face[[np.argmin(np.abs(points[face, 2] - eyes[2]))]] if len(face) else out["nose"]
    out["chin"] = face[[np.argmin(points[face, 2])]] if len(face) else out["nose"]
    shoulder = rig.data.bones["spine.04"].head_local.y
    back = np.nonzero(middle & (np.abs(points[:, 1] - shoulder) < 0.06 * np.ptp(points[:, 1])))[0]
    out["withers"] = back[[np.argmax(points[back, 2])]]
    out["tail_root"], out["tail_tip"] = parts.tail[0], np.array([parts.tip])
    return {name: np.atleast_1d(idx).astype(int) for name, idx in out.items()}


def shape_ears(points, parts, target, body, rig, breed_id, height):
    """Each upright ear rebuilt from the front photos (front, head-front: the owner's major ear reference)
    and the target: width, centre line, tip and splay from the photo outline (ear_shape.ear_profile,
    through the camera solved on the face and paws, never on the ear being drawn), depth front to back and
    the cup from the target's own ear (region.ear-own). Rows 1-5 are rings at EAR_HEIGHTS, rings bunched
    to the root; row 0 halves the step from the root ring on the skull to row 1 (it sinks into the head:
    allowed, D-EAR-1). Thickness: EAR_ROOT_MIN at row 1, EAR_FLAP_MIN beyond, at an 80 mm print of a dog `height`
    mm tall, times EAR_THICK_GAIN (not ear_least, whose extra ROOT_GAIN drew a 42 mm thick cylinder). The left ear is built, the right is its mirror.
    The ear is placed by its tip on the target ear's top (the photo gives shape and size, the target place).
    Returns the points. Trap: the cage shrinks once subdivided (an 8-ring ellipse to ~0.9 of its width), so
    the photo width is drawn EAR_WIDTH_GAIN wider; fit_base never moves these vertices (they are kept)."""
    views = photo_fit.load_views(breed_id)
    edges = np.array([e.vertices[:] for e in body.data.edges])
    proxy = photo_fit.smoothed(points, neighbours_mean(edges, len(points)))
    model = {n: proxy[i].mean(0) for n, i in model_landmarks(body, rig, parts, points).items() if not n.startswith("ear_")}
    tp = ph.coords(target.data).astype(float)
    goal = tp[weights(target.data, target.vertex_groups, ("region.ear-own.L",)) > 0.5]
    rows = parts.ear
    found = []                                                 # per view and side: (centres (k, 3), across (3,), half widths mm (k,))
    for view in EAR_VIEWS:
        v = views.get(view)
        if v is None:
            continue
        R, s, t = photo_fit.solve_camera(view, {n: m for n, m in v["marks"].items() if n in model}, model)
        to_3d = lambda q: (R[0] * (q[0] - t[0]) - R[1] * (q[1] - t[1])) / s    # on the plane through the origin facing the camera
        for side, flip in (("L", 1.0), ("R", -1.0)):
            names = [f"ear_tip.{side}", f"ear_root_front.{side}", f"ear_root_outer.{side}"]
            if not all(n in v["marks"] for n in names):
                continue
            base, axis, across, length, centres, halves = ear_shape.ear_profile(v["mask"], *(v["marks"][n] for n in names), EAR_HEIGHTS)
            at = np.array([to_3d(base + h * length * axis + c * across) for h, c in zip(EAR_HEIGHTS, centres)]) * (flip, 1, 1)
            way = (R[0] * across[0] - R[1] * across[1]) * (flip, 1, 1)
            sight = R[2] * (flip, 1, 1)
            tip = to_3d(base + length * axis) * (flip, 1, 1)  # laid by its tip on the target ear's: the camera is solved on the face and
            at += (goal[np.argmax(goal[:, 2])] - tip) * (1, 0, 1)   # paws, and where the model's head sits off the photo's (pitch) the ear landed 30-40 mm low
            for _ in range(3):                                 # depth from the target ear (its points nearest in height), slid along the
                depth = np.array([goal[np.argsort(np.abs(goal[:, 2] - c[2]))[:40], 1].mean() for c in at])   # line of sight: a camera
                at += ((depth - at[:, 1]) / sight[1])[:, None] * sight                                   # looking down moves it in Z too (40 mm low)
            found.append((at, way / np.linalg.norm(way), halves / s))
    if not found or len(goal) < 10:
        return points
    centres = np.mean([f[0] for f in found], 0)
    half_w = np.mean([f[2] for f in found], 0) * EAR_WIDTH_GAIN
    # Known debt: row 1's width is cut short by the root line (the ear reads pinched at the base). Widened to row 2's,
    # the base row sank into the skull and the head failed its distance gate (p95 2.16 mm, 2026-12-15).
    axis = centres[-1] - centres[0]
    axis /= np.linalg.norm(axis)
    across = np.mean([f[1] for f in found], 0)
    across -= (across @ axis) * axis
    across /= np.linalg.norm(across)
    back = np.cross(axis, across)                             # +Y for the left ear: the opening faces -back
    mid = len(EAR_HEIGHTS) // 2
    q = goal[np.abs((goal - centres[mid]) @ axis) < 0.1 * np.linalg.norm(centres[-1] - centres[0])] - centres[mid]
    u, n = q @ across / max(half_w[mid], 1e-6), q @ back
    front = lambda sel: n[sel].min() if sel.any() else 0.0    # the front skin is the least `back`
    least = height / PRINT_HEIGHT * EAR_THICK_GAIN * np.r_[EAR_ROOT_MIN, np.full(len(EAR_HEIGHTS) - 1, EAR_FLAP_MIN)]
    cup = float(np.clip(front(np.abs(u) < 0.3) - front(np.abs(u) > 0.6), 0, EAR_CUP_MOST * least[mid]))
    phase, turn = ear_shape.ring_slots(points[rows[1]], points[rows[1]].mean(0), across, back)
    points = points.copy()
    for j, row in enumerate(rows[1:]):
        points[row] = ear_shape.ear_ring(centres[j], across, back, half_w[j], 0.5 * least[j], cup * half_w[j] / half_w[mid], phase, turn)
    points[rows[0]] = 0.5 * (points[parts.root] + points[rows[1]])
    points[parts.mirror[rows]] = points[rows] * FLIP
    return points


def symmetrize_weights(body, mirror):
    """Every vertex group made mirror-exact: w(G, i) = w(G', mirror[i]) = their mean (G' is G with .L/.R
    swapped; a centre group with itself)."""
    mesh = body.data
    groups = {g.name: g for g in body.vertex_groups}
    table = {name: weights(mesh, [g], (name,)) for name, g in groups.items()}
    done = set()
    for name, w in table.items():
        other = k9.mirror_name(name)
        if name in done or other not in table:
            continue
        mean = 0.5 * (w + table[other][mirror])
        for group_name, values in ((name, mean), (other, mean[mirror])):
            group = groups[group_name]
            group.remove(list(range(len(mesh.vertices))))
            on = np.nonzero(values > 1e-4)[0]
            for v in on:
                group.add([int(v)], float(values[v]), "REPLACE")
        done |= {name, other}


def symmetrize_keys(body, mirror):
    """Every fit key's move from Basis made mirror-exact (the mean of each side's move and the other's mirrored)."""
    keys = body.data.shape_keys.key_blocks
    rest = key_points(body, keys[0])
    for key in keys[1:]:
        move = key_points(body, key) - rest
        key.data.foreach_set("co", (rest + 0.5 * (move + move[mirror] * FLIP)).astype(np.float32).ravel())


def symmetrize_rig(rig):
    """Bone ends mirror-exact (a .L/.R pair each the mean of itself and the other mirrored; a centre bone on
    X = 0) and rolls mirror (.R roll = -.L roll). In Edit Mode."""
    bpy.context.view_layer.objects.active = rig
    rig.hide_set(False)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    ends = {b.name: (np.array(b.head), np.array(b.tail), b.roll) for b in bones}
    for b in bones:
        o = ends[k9.mirror_name(b.name)]
        head, tail = 0.5 * (ends[b.name][0] + o[0] * FLIP), 0.5 * (ends[b.name][1] + o[1] * FLIP)
        roll = 0.5 * (ends[b.name][2] - o[2])
        if k9.mirror_name(b.name) == b.name:                  # a centre bone: its Z must lie in the middle plane
            head[0] = tail[0] = 0.0
            roll = 0.0 if abs(ends[b.name][2]) < np.pi / 2 else np.pi
        b.head, b.tail = Vector(head), Vector(tail)
        b.roll = roll
    bpy.ops.object.mode_set(mode="OBJECT")


# ---- step 1: ears and tail -----------------------------------------------------------------------

def similarity(src, dst):
    """The move, turn and uniform scale that best lays points `src` on `dst` (Umeyama): a function of (n, 3)."""
    a, b = src.mean(0), dst.mean(0)
    u, s, vt = np.linalg.svd((dst - b).T @ (src - a))
    d = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    turn = u @ d @ vt
    scale = (s * np.diag(d)).sum() / ((src - a) ** 2).sum()
    return lambda p: (np.asarray(p, float) - a) @ (scale * turn).T + b


class Parts:
    """The master layout's ear and tail vertices, and a breed's template for them (cage_parts.json)."""

    def __init__(self, breed_id):
        with open(PARTS, encoding="utf-8") as f:
            data = json.load(f)
        lay = data["layout"]
        self.ear, self.root = np.array(lay["earRows"]), np.array(lay["earRoot"])
        self.tail, self.tip, self.anchor = np.array(lay["tailRings"]), lay["tailTip"], np.array(lay["tailAnchor"])
        self.mirror = np.array(lay["mirror"])
        template = data["templates"].get(breed_id)
        source = PART_SOURCE.get(breed_id, {})
        self.ears = template if template and source.get("ear") != "target" else None
        self.tails = template if template and source.get("tail") != "target" else None
        self.locked = np.concatenate(([self.ear.ravel(), self.mirror[self.ear].ravel()] if source.get("ear") != "target" else [])
                                     + ([self.tail.ravel(), [self.tip]] if source.get("tail") != "target" else []) + [[]]).astype(int)
        self.source = {"ear": "template" if self.ears else source.get("ear", "own"), "tail": "template" if self.tails else source.get("tail", "own")}

    def place(self, p):
        """Ears and tail where they grow from in `p` (Basis points). Returns (points, {bone: (head, tail)}).
        A breed without a template keeps its own ear and tail, moved with their root."""
        p = p.copy()
        flip = np.array([-1.0, 1, 1])
        joints = {}
        t = self.ears
        for side, rows, root in (("L", self.ear, self.root), ("R", self.mirror[self.ear], self.mirror[self.root])):
            if t:
                src_root, src_rows = np.array(t["earRoot"]), np.array(t["earRows"])
                if side == "R":
                    src_root, src_rows = src_root * flip, src_rows * flip
                move = similarity(src_root, p[root])
                p[rows] = move(src_rows)
                # the first row takes up half of what the root ring and the template's root still differ by
                p[rows[0]] += 0.5 * (p[root] - move(src_root))
                for i in (1, 2, 3):
                    head, tail = (np.array(x) * (flip if side == "R" else 1) for x in t["joints"][f"ear.0{i}.L"])
                    joints[f"ear.0{i}.{side}"] = (move(head[None])[0], move(tail[None])[0])
        t = self.tails
        if t:
            move = similarity(np.array(t["tailAnchor"]), p[self.anchor])
            p[self.tail] = move(np.array(t["tailRings"]))
            p[self.tip] = move(np.array(t["tailTip"])[None])[0]
            for i in range(1, 6):
                head, tail = (np.array(x) for x in t["joints"][f"tail.0{i}"])
                joints[f"tail.0{i}"] = (move(head[None])[0], move(tail[None])[0])
        return p, joints

    def follow(self, before, after):
        """Ears and tail moved as their root ring and tail anchor moved from `before` to `after`."""
        p = after.copy()
        if self.source["ear"] != "target":
            for rows, root in ((self.ear, self.root), (self.mirror[self.ear], self.mirror[self.root])):
                p[rows] = similarity(before[root], after[root])(before[rows])
        if self.source["tail"] != "target":
            move = similarity(before[self.anchor], after[self.anchor])
            p[self.tail], p[self.tip] = move(before[self.tail]), move(before[self.tip][None])[0]
        return p


# ---- step 2 and 3: conform, head ----------------------------------------------------------------

LEGS = {"front.L": "front_paw.L front_pastern.L forearm.L upper_arm.L scapula.L", "front.R": "front_paw.R front_pastern.R forearm.R upper_arm.R scapula.R",
        "hind.L": "hind_paw.L hind_pastern.L shin.L thigh.L", "hind.R": "hind_paw.R hind_pastern.R shin.R thigh.R"}


def split_legs(body, target, height):
    """Below the chest, the target's four legs as four separate surfaces, each with the low-poly
    vertices of the same leg: {leg: (BVHTree, vertex indices)}. Why: legs stand a hand apart, and a
    vertex drawn to the NEAREST skin takes the other leg's where the two stand differently (measured:
    the Labrador's left forefoot pulled into a 2 mm stick). Each leg is first moved over, as a whole,
    to its own. Empty when the target's legs are not four apart (touching), and every vertex takes the nearest."""
    tp = ph.coords(target.data).astype(float)
    target.data.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in target.data.loop_triangles])
    y0, y1 = tp[:, 1].min(), tp[:, 1].max()
    middle = (tp[:, 1] > y0 + 0.4 * (y1 - y0)) & (tp[:, 1] < y0 + 0.6 * (y1 - y0)) & (np.abs(tp[:, 0]) < 0.3 * np.abs(tp[:, 0]).max())
    cut = 0.8 * tp[middle, 2].min()                            # under the belly and the chest: only legs
    low = tris[(tp[tris, 2] < cut).all(1)]
    parent = np.arange(len(tp))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in np.concatenate([low[:, [0, 1]], low[:, [1, 2]]]):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots = np.array([find(i) for i in low[:, 0]])
    ids, counts = np.unique(roots, return_counts=True)
    big = ids[counts > 0.05 * len(low)]
    if len(big) != 4:
        return {}, cut
    comps = {r: low[roots == r] for r in big}
    centre = {r: tp[np.unique(c)].mean(0) for r, c in comps.items()}
    front_y = np.median([c[1] for c in centre.values()])
    mesh = body.data
    label = np.array(top_bone(mesh, body.vertex_groups, {b for bones in LEGS.values() for b in bones.split()}))
    base = ph.coords(mesh).astype(float)
    out = {}
    both = np.concatenate([tp, tp * FLIP])                    # the leg and the other side's leg mirrored: a symmetric pair
    of = {}
    for leg, bones in LEGS.items():
        side = 1 if leg.endswith(".L") else -1
        of[leg] = next((r for r in big if np.sign(centre[r][0]) == side and (centre[r][1] < front_y) == leg.startswith("front")), None)
    if None in of.values() or len(set(of.values())) != 4:
        return {}, cut
    for leg, bones in LEGS.items():
        mine = np.nonzero(np.isin(label, bones.split()) & (base[:, 2] < cut))[0]
        other = of[k9.mirror_name(leg)]
        tri = np.concatenate([comps[of[leg]], comps[other][:, ::-1] + len(tp)])
        out[leg] = (BVHTree.FromPolygons([tuple(p) for p in both], [tuple(t) for t in tri]), mine, both[np.unique(tri)])
    return out, cut


def move_legs(points, legs, cut):
    """Each leg, below the chest, moved over (X, Y) as a whole onto its own target leg; the move fades
    out towards the chest so the leg does not tear from the body."""
    points = points.copy()
    for _tree, mine, theirs in legs.values():
        band = lambda p: (p[:, 2] > 0.15 * cut) & (p[:, 2] < 0.85 * cut)
        shift = theirs[band(theirs)].mean(0) - points[mine][band(points[mine])].mean(0)
        shift[2] = 0
        fade = np.clip((cut - points[mine, 2]) / (0.3 * cut), 0, 1)
        points[mine] += fade[:, None] * shift
    return points


def ear_trees(target, parts, points):
    """For ears taken from the target: each of the target's own ears (its region.ear-own tag) as a
    surface of its own with the master layout's ear vertices, and the target WITHOUT its ears for every
    other vertex. Why: a drop ear lies on the cheek, and a cheek vertex drawn to the nearest skin takes
    the ear's; an ear vertex takes the cheek's, and the ear comes out a strip (measured on the Labrador).
    The rest is ALWAYS without the target's own ears, and without its own tail where the dog wears a
    template tail. Why: a template-eared dog's skull vertices drawn to the target's fused ear spike made
    fins at the ear roots (French Bulldog, 2026-12-14).
    Returns ({"ear.L": (tree, vertices, target points), ...}, tree for the rest)."""
    tp = ph.coords(target.data).astype(float)
    target.data.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in target.data.loop_triangles])
    out, own_faces = {}, np.zeros(len(tris), bool)
    for side, rows in (("L", parts.ear), ("R", parts.mirror[parts.ear])):
        tag = weights(target.data, target.vertex_groups, (f"region.ear-own.{side}",)) > 0.5
        own_faces |= tag[tris].any(1)
        mine = tag[tris].all(1)
        if parts.source["ear"] != "target" or mine.sum() < 50:   # a template ear, or no ear found on this side
            continue
        out[f"ear.{side}"] = (BVHTree.FromPolygons([tuple(p) for p in tp], [tuple(t) for t in tris[mine]]), rows.ravel(), tp[np.unique(tris[mine])])
    if parts.source["tail"] != "target":
        own_faces |= (weights(target.data, target.vertex_groups, ("region.tail-own",)) > 0.5)[tris].any(1)
    rest = BVHTree.FromPolygons([tuple(p) for p in tp], [tuple(t) for t in tris[~own_faces]])
    return out, rest


def even_paws(body, points, rounds=6):
    """The master's paws evened before the conform: its toes are cut deep and the generated toes are
    shallow; drawn onto them, each groove pinched into a fin 0.4 mm thick at an 80 mm print and the
    folds took the paw's detail away. Evened after the conform instead, the paws shrank 9 mm.
    Known debt: four toe tips still close to a point (toes 0 mm at 80 mm; the master's own claws
    measure 0.47). Tried and dropped: the toe laid back whole as the master made it (paw 5 mm off the
    target), pinched edges evened (the paw folded under the fit keys), each toe spread about its
    centre, the claws evened, thin spots pushed out in the detail (toes 0.18 mm; the body 1 mm further
    off)."""
    paw = weights(body.data, body.vertex_groups, ("front_paw.", "hind_paw.")) > 0.5
    mean = neighbours_mean(np.array([e.vertices[:] for e in body.data.edges]), len(points))
    points = points.copy()
    for _ in range(rounds):
        points[paw] = mean(points)[paw]
    # Blunt the toe tips: the master's claws are tiny pinched rings (TOE tag) that subdivide to a point,
    # 0.01 to 0.06 mm thick at an 80 mm print. Evened into the toe, the tip is a round dome.
    claw = cage.tags_of(body.data) == cage.TOE
    for _ in range(CLAW_BLUNT):
        points[claw] = mean(points)[claw]
    return points


def thicken_rows(points, rows, least):
    """Each ear row (a loop round the flap) spread across its thinnest axis to at least `least` (one
    number, or one per row: the root rows thicker, tapering to the tip). Why: a true Labrador ear is 3 to
    5 mm thick, 0.45 mm at an 80 mm print; it must print (EAR_FLAP_MIN, EAR_ROOT_MIN)."""
    points = points.copy()
    least_of = np.broadcast_to(np.asarray(least, float), (len(rows),))
    for row, least in zip(rows, least_of):
        ring = points[row]
        c = ring.mean(0)
        _, _, v = np.linalg.svd(ring - c, full_matrices=False)
        across = v[1]                                         # the row's own plane: v[0] along the flap's width, v[1] its thickness
        t = (ring - c) @ across
        if np.ptp(t) < least:
            points[row] += ((least / max(np.ptp(t), 1e-6) - 1) * t)[:, None] * across
    return points


def thicken_rings(points, rings, least, grow=None):
    """Each tail ring spread about its centre, in its own plane, until its narrower width is at
    least `least`, never more than TAIL_GROW times. Why: a template tail (the French Bulldog's screw)
    measured 0.7 mm at the print; grown to the full rule, its touching turns crossed (828 pairs)."""
    points = points.copy()
    for ring in rings:
        c = points[ring].mean(0)
        _, _, v = np.linalg.svd(points[ring] - c, full_matrices=False)
        narrow = np.ptp((points[ring] - c) @ v[1])
        least_here = min(least, (grow or TAIL_GROW) * narrow)            # a tight screw tail's rings touch: grown more, they cross
        if narrow < least_here:
            flat = (points[ring] - c) @ v[2]                  # off the ring's plane: kept
            points[ring] = c + ((points[ring] - c) - flat[:, None] * v[2]) * (least_here / max(narrow, 1e-6)) + flat[:, None] * v[2]
    return points


def move_ears(points, ears, parts, least):
    """Each ear laid over its own target ear: the master's ear moved, turned and stretched along its
    length and width (not its thickness) to the target ear's spread, fading to nothing at the root row.
    It is then kept out of the conform. Why: drawn to the nearest skin, a broad flap's edges are never
    reached and the ear comes out a narrow strip (measured on the Labrador: two thirds of the width)."""
    points = points.copy()
    for (_tree, mine, theirs) in ears.values():
        rows = mine.reshape(parts.ear.shape)
        ours = points[rows].reshape(-1, 3)
        c0, c1 = ours.mean(0), theirs.mean(0)
        _, s0, v0 = np.linalg.svd(ours - c0, full_matrices=False)
        _, s1, v1 = np.linalg.svd(theirs - c1, full_matrices=False)
        v0[:2] *= np.sign((v0[:2] * v1[:2]).sum(1))[:, None]  # length and width the same way round as the target's
        v0[2], v1[2] = np.cross(v0[0], v0[1]), np.cross(v1[0], v1[1])   # Trap: a thickness axis turned over is a mirror, and the ear comes out inside out
        stretch = np.array([s1[0] / s0[0] * np.sqrt(len(ours) / len(theirs)), s1[1] / s0[1] * np.sqrt(len(ours) / len(theirs)), 1.0])
        laid = ((ours - c0) @ v0.T * stretch) @ v1 + c1
        for j, row in enumerate(rows):
            share = (j + 1) / len(rows)
            points[row] += share * (laid[j * rows.shape[1]:(j + 1) * rows.shape[1]] - points[row])
        points = thicken_rows(points, rows[1:], least)
    return points


PRINT_HEIGHT = 80.0          # mm: the print size the thin-part rules are held at
# The ear is a VOLUME, not a sheet (owner, 2026-12-14: "the ear cannot be that thin"). Held on the SUBDIVIDED
# dog scaled to an 80 mm print. A true ear there is about 0.5 mm, which breaks off or never prints: these are
# exaggerated on purpose, for print strength. The guard (thinnest + gates) fails the dog below them.
EAR_FLAP_MIN = 2.5           # mm at 80 mm: the flap, across its thickness
EAR_ROOT_MIN = 4.0           # mm at 80 mm: where the ear meets the skull; the rows between taper smoothly
EAR_GAP_MIN = 1.0            # mm at 80 mm: a hanging ear's clear gap to the cheek (a thinner gap prints as a crack)
ROOT_GAIN = 1.45             # more again at the root: its first row sits beside the root ring on the skull, which is not thickened, and the subdivision averages the two (French Bulldog: 2.8 mm measured for 4)
CAGE_GAIN = 1.6              # cage row thickness / subdivided thickness: Catmull-Clark rounds an 8-vertex ring in (calibrated on the French Bulldog)
TAIL_TIP_GROW = 2.2          # the last two tail rings may grow more (French Bulldog: tip 0.82 mm at TAIL_GROW)
TAIL_GROW = 1.5              # the most a tail ring is widened, of its own width
TAIL_PRINT = 2.8             # mm at 80 mm: a tail ring's cage width, ~2 mm once subdivided
EAR_GAP = EAR_GAP_MIN * 1.8  # mm at 80 mm: how far hug_ears hangs a laid ear's inner skin off the cheek (the smoothing pulls it in)


def ear_least(rows, height):
    """Cage thickness per ear row (rows[1:], root to tip) that gives EAR_ROOT_MIN at the root and
    EAR_FLAP_MIN from the middle out once subdivided, at an 80 mm print of a dog `height` mm tall."""
    to_dog = height / PRINT_HEIGHT * CAGE_GAIN
    share = np.clip(np.arange(rows) / max(rows / 2, 1), 0, 1)     # root row 0, half way and beyond 1
    return to_dog * (EAR_ROOT_MIN * ROOT_GAIN + share * (EAR_FLAP_MIN - EAR_ROOT_MIN * ROOT_GAIN))


def hug_ears(points, ears, parts, rest, gap):
    """A laid ear moved out, row by row, until it hangs `gap` (mm of dog) off the head, not through the cheek.
    Out only: pulled in, the rows by the root went into the skull. The root row stays.
    Returns (points, [(row, the way out)]) for fit_base to lift a row that still crosses."""
    points = points.copy()
    ways = []
    for side, rows in (("L", parts.ear), ("R", parts.mirror[parts.ear])):
        if f"ear.{side}" not in ears:
            continue
        for row in rows[1:]:
            hits = [rest.find_nearest(tuple(p)) for p in points[row]]
            off = np.array([(points[i] - np.array(h[0])) @ np.array(h[1]) for i, h in zip(row, hits)])
            way = np.mean([np.array(h[1]) for h in hits], axis=0)
            way /= np.linalg.norm(way)
            points[row] += max(0.0, gap - off.min()) * way
            ways.append((row, way))
    return points, ways


def skin_tree(body, points, without):
    """The low-poly mesh at `points` as a BVHTree, leaving out every face that has one of `without`."""
    skip = np.zeros(len(points), bool)
    skip[without] = True
    faces = [tuple(p.vertices) for p in body.data.polygons if not skip[list(p.vertices)].any()]
    return BVHTree.FromPolygons([tuple(p) for p in points], faces)


def normal_place(tree, point, normal, reach):
    """Where the line through `point` along its own normal (out or in, the nearer) meets target skin that
    faces the same way, within `reach`; `point` itself if nowhere.
    Why for the head: drawn to the NEAREST skin, a vertex slides along the surface towards whatever bulges
    nearest (the muzzle bunched, the skull quads stretched, the rings round each eye pulled into a star:
    the French Bulldog, 2026-12-14). Moved only along its normal, it keeps its place in the layout, and the
    tangential relax in conform() keeps the quads even."""
    found = [h for h in (tree.ray_cast(tuple(point), tuple(way * normal), reach) for way in (1, -1))
             if h[0] is not None and h[1].dot(Vector(normal)) > 0.2]
    return np.array(min(found, key=lambda h: h[3])[0]) if found else point


def conform(body, points, tree, locked, legs=None, head=None, reach=0.0):
    """Step 2, on Basis points; `locked` vertices do not move; a leg vertex is drawn to its own leg only
    (split_legs); a `head` vertex (mask) only along its normal (normal_place, within `reach` mm). Returns
    the points."""
    mesh = body.data
    edges = np.array([e.vertices[:] for e in mesh.edges])
    mean = neighbours_mean(edges, len(points))
    free = np.ones(len(points), bool)
    free[locked] = False
    own = [tree] * len(points)
    for leg_tree, mine, _ in (legs or {}).values():
        for i in mine:
            own[i] = leg_tree
    for evenings in CONFORM:
        mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
        mesh.update()
        normals = ph.coords(mesh, "normal").astype(float)
        on_head = head if head is not None else np.zeros(len(points), bool)
        pull = np.array([p if not f else normal_place(t, p, n, reach) if h else facing_place(t, p, n)
                         for t, p, n, f, h in zip(own, points, normals, free, on_head)]) - points
        for _ in range(evenings):
            pull = 0.5 * pull + 0.5 * mean(pull)
            pull[~free] = 0
        points = points + STEP * pull
        slide = mean(points) - points                         # along the skin only: keeps loops evenly spaced
        slide = slide - (slide * normals).sum(1, keepdims=True) * normals
        points[free] += 0.3 * slide[free]
    return points


def forms_of(body):
    """The master layout's sculpted eyes (lids, eyeball), read from the cage's k9_tag:
    [(vertices, the ring of vertices round them)], left eye first.
    Why: the generated surface has blobs for eyes; drawn onto it, a clear eye becomes a slit (the
    prototype). The eye is set where the photos put it (place_eyes) and the skin round it conformed."""
    tags = cage.tags_of(body.data)
    x = ph.coords(body.data)[:, 0]
    edges = np.array([e.vertices[:] for e in body.data.edges])
    eye = np.isin(tags, (cage.EYE_DARK, cage.EYE_RIM))
    out = []
    for mask in (eye & (x > 0), eye & (x < 0)):
        inside = np.nonzero(mask)[0]
        touching = edges[mask[edges].any(1) & ~mask[edges].all(1)]
        out.append((inside, np.setdiff1d(touching.ravel(), inside)))
    return out


def frame(points):
    """Centre, long axis, short axis, normal (the axis of least spread) of a patch of points."""
    centre = points.mean(0)
    _, _, vt = np.linalg.svd(points - centre)
    return centre, vt[0], vt[1], vt[2]


EYE_RIGID = False           # experiment: eye form scaled and locked (True) or warped and conformed along normals (False)
EYE_LIDS = 1.3              # the eye form (lids round the fissure) over the photo's eye width: scaled to the fissure alone, the eye read as a dot once subdivided
EYE_FADE = 3                 # edge rings round an eye form over which its move fades out (soft, like proportional editing)


def place_eyes(breed_id, points, normals, forms, tree, target_points, height, carve, edges, head_w, anchors, nose_form):
    """Each eye form (lids, eyeball and the ring round them) moved, turned and scaled as a whole onto the
    place EYES gives on the target's face, so the eye is where and as wide as the photos put it; the move
    fades out over EYE_FADE edge rings round it, so the face's loops follow it and none collapses. The form
    is then LOCKED out of the conform (the caller): drawn onto the target's blob of an eye, its rings
    pinched into a star (French Bulldog, 2026-12-14).
    Tried and dropped: only the inside moved and the rings left to the conform (the stars); the inside
    laid flat riding its ring (it folded through the conformed ring).
    First the whole head is warped (thin plate, breed_landmarks.warp) so the eye forms' centres and the nose
    tip land on the target's, with `anchors` (neck and ear-root vertices) held still; blended by `head_w`
    (the head bones' weight). Why: the master layout is a Labrador's; a French Bulldog's eye sits beside its
    nose. Projected straight on, the long muzzle's loops bunched at the nose and the eye rings were dragged
    into it. Warped first, every loop is already about where it belongs, and the conform moves it only
    along its normal. Returns (points, report)."""
    eye = EYES.get(breed_id)                                 # each placed eye is added to `carve`: (centre, normal, long axis, width)
    if not eye:
        return points, None
    head = target_points[target_points[:, 2] > 0.5 * height]
    tip = head[np.argmin(head[:, 1])]                         # the nose tip: the head's frontmost point
    y, z = tip[1] + eye["behind"] * height, tip[2] + eye["above"] * height
    slab = head[(np.abs(head[:, 1] - y) < 0.01 * height) & (np.abs(head[:, 2] - z) < 0.01 * height)]
    half = np.percentile(np.abs(slab[:, 0]), 90)              # skull half width at eye height (ears lie lower and further back)
    points = points.copy()
    out = []
    hits = [tree.ray_cast((side * eye["out"] * half, y - height, z), (0, 1, 0), 2 * height) for side in (1, -1)]
    if any(h[0] is None for h in hits):
        return points, None
    flip = np.array([-1.0, 1.0, 1.0])
    # One face normal for both eyes, mirrored. Why: the generated face is not quite symmetric, and
    # each eye turned to its own hit came out tilted apart (the left one edge on, its lower lid
    # folding under the head-size and skull-width keys).
    left = np.array(hits[0][1]) + np.array(hits[1][1]) * flip
    left /= np.linalg.norm(left)
    # Each form is carried whole (several of its own vertices as landmarks, all moved alike), so the warp
    # moves the eye and the nose pad without squeezing them: with one landmark each, the nose pad came out
    # 11 mm wide instead of 24 and its rings bunched (French Bulldog).
    src, dst = {}, {}
    nose_front = points[nose_form][np.argmin(points[nose_form][:, 1])]
    eye_ring = forms[0][1]
    for name, form, shift in (("e", eye_ring, np.array(hits[0][0]) - points[np.concatenate(forms[0])].mean(0)), ("n", nose_form, tip - nose_front)):
        for i, v in enumerate(form[points[form][:, 0] >= -1e-6][::2]):
            src[f"{name}{i}"], dst[f"{name}{i}"] = points[v], points[v] + shift
    for i, a in enumerate(anchors):
        src[f"a{i}"] = dst[f"a{i}"] = points[a]
    moved = marks.warp(src, dst, smooth=0.0)(points)
    points = points + np.clip(head_w, 0, 1)[:, None] * (moved - points)
    for side, (inside, ring), hit in zip((1, -1), forms, hits):
        place = np.array(hit[0])
        normal = left if side > 0 else left * flip
        c0, a0, _b0, n0 = frame(points[ring])
        n0 = n0 if n0 @ normals[ring].sum(0) > 0 else -n0     # out of the head, as the face's normal is
        long_ = np.cross(normal, (0, 0, 1))
        long_ /= np.linalg.norm(long_)
        long_ = long_ if long_ @ a0 > 0 else -long_
        wide = max(np.ptp((points[inside] - c0) @ a0), np.ptp((points[inside] - c0) @ _b0))
        scale = EYE_LIDS * eye["width"] * height / max(wide, 1e-6)    # lids and all: the fissure inside them is the photo's eye
        src = np.stack([a0, np.cross(n0, a0), n0])
        dst = np.stack([long_, np.cross(normal, long_), normal])
        turn = dst.T @ src
        both = np.concatenate([inside, ring])
        move = (points - c0) @ (scale * turn).T + place - SINK * eye["width"] * height * normal - points
        share = np.zeros(len(points))
        share[both] = 1.0
        reached = share > 0
        for step_ in range(1, EYE_FADE + 1):                  # ring by ring outwards: 3/4, 1/2, 1/4 of the move
            nxt = np.zeros(len(points), bool)
            nxt[edges[reached[edges].any(1)].ravel()] = True
            nxt &= ~reached
            share[nxt] = 1 - step_ / (EYE_FADE + 1)
            reached |= nxt
        if EYE_RIGID:
            points = points + share[:, None] * move
        out.append([round(float(v) * MM, 1) for v in place])
        carve.append((place, normal, long_, eye["width"] * height))
    return points, {"eyesMm": out, "widthMm": round(eye["width"] * height * MM, 1)}


def correct_head(breed_id, points):
    """Step 3: HEAD_FIXES for this breed, each a soft move (Gaussian falloff). Returns (points, moved mask)."""
    moved = np.zeros(len(points), bool)
    for _what, centre, radius, move in HEAD_FIXES.get(breed_id, []):
        fall = np.exp(-(((points - np.array(centre)) ** 2).sum(1)) / (radius ** 2))
        points = points + fall[:, None] * np.array(move)
        moved |= fall > 0.05
    return points, moved


def set_basis(body, points):
    """New rest points; every fit key keeps its move from rest."""
    mesh = body.data
    keys = mesh.shape_keys.key_blocks
    old = np.empty(len(points) * 3, dtype=np.float32)
    keys[0].data.foreach_get("co", old)                       # Trap: Basis, not mesh.vertices, which conform() has already moved
    old = old.reshape(-1, 3).astype(float)
    for key in keys:
        at = np.empty(len(old) * 3, dtype=np.float32)
        key.data.foreach_get("co", at)
        key.data.foreach_set("co", (at.reshape(-1, 3) + (points - old)).astype(np.float32).ravel())
    mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
    mesh.update()


# ---- step 4: joints -----------------------------------------------------------------------------

def move_joints(rig, body, before, after, laid):
    """Every bone moves with the mean move of the vertices it holds (a bone holding none, with its
    parent); a joint two connected bones share takes the mean of both. `laid`: {bone: (head, tail)}
    placed outright (the template's ear and tail chains).
    Trap: a chain root is disconnected before it is laid. Left connected, moving tail.01's head would
    drag the pelvis bone's tail, turn the pelvis's axes, and every pose would turn with it."""
    mesh = body.data
    move = after - before
    shift = {}
    for bone in rig.data.bones:                                # parents come first in this list
        group = body.vertex_groups.get(bone.name)
        w = weights(mesh, [group], (bone.name,)) if group else np.zeros(len(move))
        shift[bone.name] = (w[:, None] * move).sum(0) / w.sum() if w.sum() > 1e-6 else shift.get(bone.parent.name if bone.parent else "", np.zeros(3))
    bpy.context.view_layer.objects.active = rig
    rig.hide_set(False)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones
    ends = {}
    for b in bones:
        head = np.array(b.head) + (shift[b.name] + shift[b.parent.name]) / 2 if b.parent and b.use_connect else np.array(b.head) + shift[b.name]
        ends[b.name] = [head, np.array(b.tail) + shift[b.name]]
    for b in bones:
        if b.parent and b.use_connect:
            ends[b.parent.name][1] = ends[b.name][0]
    for name, (head, tail) in laid.items():
        ends[name] = [np.array(head), np.array(tail)]
        if name.endswith(("01.L", "01.R")) or name == "tail.01":
            bones[name].use_connect = False
    for b in bones:
        roll = b.roll
        b.head, b.tail = Vector(ends[b.name][0]), Vector(ends[b.name][1])
        b.roll = roll
    bpy.ops.object.mode_set(mode="OBJECT")


# ---- step 5 and 6: smooth surface onto the target, detail ---------------------------------------

def part_mask(low):
    """Per vertex of the subdivided dog: True where an ear or tail bone holds it most. Cached for the build
    (the topology does not change after the Multires is added; a Subdivision base has the same count)."""
    mesh = evaluated(low)
    bones = {b.name for b in low.parent.data.bones} if low.parent else set()
    mask = np.array([x.startswith(EAR_TAIL) for x in top_bone(mesh, low.vertex_groups, bones)])
    bpy.data.meshes.remove(mesh)
    return mask


def crossing_vertices(points, quads, is_part=None):
    """The vertices of every triangle that crosses another (each quad split both ways, as ph.self_hits
    counts), leaving out an ear or the tail sunk into the body (`is_part`, see split_crossings): those are
    allowed, and opening them would flatten the ear's root."""
    tris = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]], quads[:, [0, 1, 3]], quads[:, [1, 2, 3]]])
    tree = BVHTree.FromPolygons([tuple(p) for p in points], [tuple(t) for t in tris])
    sets = [set(t) for t in tris.tolist()]
    part = is_part[tris].all(1) if is_part is not None else np.zeros(len(tris), bool)
    body = (~is_part[tris]).all(1) if is_part is not None else np.zeros(len(tris), bool)
    hit = {i for a, b in tree.overlap(tree) if a < b and not sets[a] & sets[b] and not ((part[a] and body[b]) or (part[b] and body[a]))
           for i in (*tris[a], *tris[b])}
    return np.array(sorted(hit), dtype=int)


def fit_base(low, keep, lifts=(), mirror=None):
    """Step 5. Why: smoothing pulls a mesh inwards, so the base is moved out by half the miss per round
    (a full step overshoots a thin part into spikes), never more than OUT_MOST of its edges' length.
    `keep` vertices (template ears and tail, eyes) are left as placed. Where the smooth surface then
    crosses itself (a nostril's rings drawn onto one nose skin, a deep fold whose walls met), the base
    vertices there and two rings round them take their neighbours' mean, round after round: the fold
    opens flat, and the Multires detail puts the target's nostril back. Half steps on one ring did not
    part them (measured: the Labrador's nose, 59 vertices before and after). A kept group (`lifts`:
    [(vertices, unit direction)], a laid ear row or an eye) is never evened: it is lifted LIFT off the head.
    Returns the miss left (mm) and the crossing vertices of the smooth surface (0 is the aim)."""
    for key in low.data.shape_keys.key_blocks[1:]:
        key.value = 0.0
    md = next(m for m in low.modifiers if m.type == "SUBSURF")
    md.levels, md.show_viewport = LEVELS, True
    target = ph.coords(low.data).astype(float).copy()
    count = len(target)
    edges = np.array([e.vertices[:] for e in low.data.edges])
    mean = neighbours_mean(edges, count)

    def smooth_now():
        mesh = evaluated(low)
        points, quads = ph.coords(mesh).astype(float), np.array([p.vertices[:] for p in mesh.polygons])
        bpy.data.meshes.remove(mesh)
        return points, quads
    length = np.linalg.norm(target[edges[:, 0]] - target[edges[:, 1]], axis=1)
    edge_mean = np.bincount(edges.ravel(), np.repeat(length, 2), count) / np.maximum(np.bincount(edges.ravel(), minlength=count), 1)
    most = OUT_MOST * edge_mean
    most[keep] = 0
    kept = np.zeros(count, bool)
    kept[keep] = True                                         # a laid ear or an eye is never evened away
    out = np.zeros_like(target)
    for _ in range(6):
        out += 0.5 * (target - smooth_now()[0][:count])       # Subdivision keeps the base vertices first, in order
        out *= np.minimum(1, most / np.maximum(np.linalg.norm(out, axis=1), 1e-12))[:, None]
        set_basis(low, symmetrize(target + out, mirror))
    first, lifted = None, 0
    is_part = part_mask(low)
    for _ in range(OPEN_ROUNDS):
        smooth, quads = smooth_now()
        bad = crossing_vertices(smooth, quads, is_part)
        first = len(bad) if first is None else first
        if not len(bad):
            break
        base = ph.coords(low.data).astype(float)
        near = np.zeros(count)
        near[nearest_index(base, smooth[bad])] = 1           # the base vertices nearest the crossing smooth points
        near = mean(near) > 0
        for group, way in lifts:                              # a laid ear or an eye that crosses is lifted off, whole
            if near[group].any():
                base[group] += LIFT * way
                lifted += 1
        near = (mean(near.astype(float)) > 0) & ~kept          # two rings round them: a nostril's inner rings fold flat
        base[near] = mean(base)[near]
        set_basis(low, symmetrize(base, mirror))             # a crossing on one side opens both: the dog stays symmetric
    miss = target - smooth_now()[0][:count]
    return {"missMm": round(float(np.linalg.norm(miss, axis=1).max()) * MM, 3), "smoothCrossingVertices": len(crossing_vertices(*smooth_now(), is_part)), "before": first, "lifted": lifted}


def add_detail(low, tree, height, eyes=()):
    """Step 6's Multires: its top level is laid on the target. Each point goes to the nearest place on
    it whose skin faces the way the point's does; what the group k9.plain holds (template ears and tail,
    eyes, nose, corrected head) stays smooth; a move is
    capped at REACH x height and a spike (SPIKE x its neighbours' mean) evened; wherever the result
    crosses itself the detail is taken out by halves. Returns crossing counts and what was capped."""
    md = cage.swap_smoothing(low, "MULTIRES")                 # in the Subdivision's place: before the Armature
    mesh = evaluated(low)
    smooth, normals = ph.coords(mesh).astype(float), ph.coords(mesh, "normal").astype(float)
    quads = np.array([p.vertices[:] for p in mesh.polygons])
    edges = np.array([e.vertices[:] for e in mesh.edges])
    plain = weights(mesh, low.vertex_groups, ("k9.plain",))
    bpy.data.meshes.remove(mesh)
    mean = neighbours_mean(edges, len(smooth))
    move = np.array([facing_place(tree, p, n) for p, n in zip(smooth, normals)]) - smooth
    move *= np.clip(1 - np.broadcast_to(plain, len(move)), 0, 1)[:, None]                 # a soft edge where the template ear meets the head
    far = np.linalg.norm(move, axis=1)
    capped = int((far > REACH * height).sum())
    move *= np.minimum(1, REACH * height / np.maximum(far, 1e-12))[:, None]
    spikes = 0
    for _ in range(3):
        around = np.linalg.norm(mean(move), axis=1)
        spike = np.linalg.norm(move - mean(move), axis=1) > SPIKE * np.maximum(around, 0.5)
        spikes += int(spike.sum())
        move[spike] = mean(move)[spike]
    paw = weights(mesh_labels := evaluated(low), low.vertex_groups, ("front_paw.", "hind_paw.")) > 0.5
    bpy.data.meshes.remove(mesh_labels)
    for _ in range(PAW_EVEN):                                 # Why: laid point by point, the detail between the toes folded, and
        move[paw] = mean(move)[paw]                           # the take-out below then halved half the paw away (sole 8 mm off)
    inward = np.minimum((move * normals).sum(1), 0)           # and a groove cut deeper than PAW_IN closed into a slit (0 mm through)
    move[paw] -= (np.minimum(inward + PAW_IN, 0)[:, None] * normals)[paw]
    pair = mirror_map(smooth, 0.01)                           # the base is symmetric, so its subdivision pairs exactly
    points = symmetrize(carve_eyes(smooth + move, eyes), pair)
    is_part = part_mask(low)
    report_smooth = len(crossing_vertices(smooth, quads, is_part))     # more than 0: the low-poly mesh itself crosses, and no detail can cure that
    left = 0
    for _ in range(RESHAPES):                                 # a reshape is not exact to the last hair: count on what it made
        for _ in range(CROSSING_ROUNDS):
            bad = crossing_vertices(points, quads, is_part)
            left = len(bad)
            if not left:
                break
            wide = np.zeros(len(points))
            wide[bad] = 1
            wide = mean(mean(wide)) > 0                       # and their neighbours' neighbours
            wide |= wide[pair]                                # both sides, or the detail goes lopsided
            points[wide] = 0.5 * points[wide] + 0.5 * smooth[wide]
        cage.reshape_detail(low, md, symmetrize(points, pair))
        mesh = evaluated(low)
        points = ph.coords(mesh).astype(float)
        bpy.data.meshes.remove(mesh)
        left = len(crossing_vertices(points, quads, is_part))
        if not left:
            break
    return {"smooth": report_smooth, "left": left, "capped": capped, "spikes": spikes}


def carve_eyes(points, eyes):
    """Each eye cut into the detail at its place: an almond fissure (EYE_SHAPE wide over high), the
    eyeball a low dome in it, a soft lid rim round it. Moves along the face's normal only.
    Why carved: the target's eye is a blob, and the master's eye form, laid on a face it was not
    made for, folded through itself (the Labrador's lower lids)."""
    points = points.copy()
    for centre, normal, long_, width in eyes:
        up = np.cross(normal, long_)
        rel = points - centre
        a, b, n = rel @ long_ / (width / 2), rel @ up / (EYE_SHAPE * width / 2), rel @ normal
        near = (np.abs(n) < 0.6 * width) & (a * a + b * b < 2.6)
        r = np.sqrt(a * a + b * b)
        lift = EYE_DEPTH * np.where(r < 1, -0.10 * width + 0.14 * width * np.sqrt(np.clip(1 - r * r, 0, 1)),
                                    np.where(r < 1.6, 0.035 * width * np.sin(np.pi * (r - 1) / 0.6), 0.0))
        points[near] += lift[near, None] * normal
    return points


def key_points(body, key):
    flat = np.empty(len(body.data.vertices) * 3, dtype=np.float32)
    key.data.foreach_get("co", flat)
    return flat.reshape(-1, 3).astype(float)


def rider(parts, ears):
    """ride(rest, at) -> at: under a fit key a laid ear is carried as its root ring's centre moves,
    not by the master ear's own key moves: those were made for an ear where the master's hung, and
    on the laid ear they pushed it through the cheek (head size, skull width). Carried, not turned or
    scaled: turned with its root ring, the ear's tip swung into the neck at the small head size.
    Tried and dropped: the eyes carried on their rings (the ring bends and the rigid eye folds on it)."""
    groups = [(rows[1:].ravel(), root) for side, rows, root in
              (("L", parts.ear, parts.root), ("R", parts.mirror[parts.ear], parts.mirror[parts.root])) if f"ear.{side}" in ears]

    def ride(rest, at):
        at = at.copy()
        for inside, ring in groups:
            at[inside] = rest[inside] + (at[ring] - rest[ring]).mean(0)
        return at
    return ride


def tame_keys(low, ride, mirror, rounds=16):
    """Where a fit key at its end makes the exported dog cross itself, that key's move is halved there
    (and within TAME_REACH edges round), round after round, until it does not. Returns {key: share of its vertices
    tamed} for every key that needed it, and the keys still crossing after `rounds`.
    Why: the keys were made on the master's shape; reshaped to a breed, a few of their moves now press
    one skin into another (a jowl into the neck at a small head size). Trap: a laid ear or an eye
    halved on its own stays behind while the head round it moves, and folds; `ride` lays them again
    on their rings after every round (and once before the first)."""
    keys = low.data.shape_keys.key_blocks
    rest = key_points(low, keys[0])
    edges = np.array([e.vertices[:] for e in low.data.edges])
    reach = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1).mean()
    tamed, left = {}, {}
    is_part = part_mask(low)
    mesh = evaluated(low)
    quads = np.array([p.vertices[:] for p in mesh.polygons])
    bpy.data.meshes.remove(mesh)
    for key in keys[1:]:
        key.data.foreach_set("co", symmetrize(ride(rest, key_points(low, key)), mirror).astype(np.float32).ravel())
        touched = np.zeros(len(rest), bool)
        for _ in range(rounds):
            key.value = 1.0
            mesh = evaluated(low)
            points = ph.coords(mesh).astype(float)
            bpy.data.meshes.remove(mesh)
            bad = np.array(split_crossings(points, quads, is_part)[2]).reshape(-1, 3)   # the gate's own count (count_crossings), not a look-alike
            key.value = 0.0
            if not len(bad):
                break
            at = key_points(low, key)
            near = np.zeros(len(rest), bool)                  # every base vertex within TAME_REACH of a crossing: counted in rings,
            for chunk in np.array_split(bad, max(1, len(bad) // 256)):        # a paw crossing under a chest key was 3 rings
                near |= (np.linalg.norm(at[:, None] - chunk[None], axis=2) < TAME_REACH * reach).any(1)   # from the paw's own moved vertices
            touched |= near
            at[near] = rest[near] + 0.5 * (at[near] - rest[near])
            key.data.foreach_set("co", symmetrize(ride(rest, at), mirror).astype(np.float32).ravel())   # tamed on both sides
        else:
            left[key.name] = len(bad)
        if touched.any():
            tamed[key.name] = round(float(touched.mean()), 3)
    return tamed, left


# ---- step 7: tags, measures ---------------------------------------------------------------------

CHAINS = {"ear-own.L": ["ear.01.L", "ear.02.L", "ear.03.L"], "ear-own.R": ["ear.01.R", "ear.02.R", "ear.03.R"],
          "tail-own": ["tail.01", "tail.02", "tail.03", "tail.04", "tail.05"]}


def tag_own_parts(body):
    """region.ear-own.L/.R and region.tail-own become the weight their chain holds, so "tag over half"
    and "chain holds over half" are the same vertices (the app cuts by the weight). Returns their sizes."""
    out = {}
    for part, bones in CHAINS.items():
        held = weights(body.data, [body.vertex_groups[b] for b in bones if b in body.vertex_groups], tuple(bones))
        old = body.vertex_groups.get(f"region.{part}")
        if old:
            body.vertex_groups.remove(old)
        group = body.vertex_groups.new(name=f"region.{part}")
        for v in np.nonzero(held > 0.01)[0]:
            group.add([int(v)], float(min(held[v], 1)), "REPLACE")
        out[part] = int((held > 0.5).sum())
    return out


def stats(values):
    return [round(float(values.mean()), 3), round(float(np.percentile(values, 95)), 3), round(float(values.max()), 2)] if len(values) else None


def measure(low, target, target_tree):
    """mm between the subdivided dog and the target, both ways, for the BODY (no head, ears or tail:
    the head is the photos', not the target's) and for the head alone: [mean, 95th percentile, max],
    and the bone at the body's max."""
    mesh = evaluated(low)
    tree, points = tri_tree(mesh)
    bones = {b.name for b in low.parent.data.bones} if low.parent else set()
    label = np.array(top_bone(mesh, low.vertex_groups, bones))
    bpy.data.meshes.remove(mesh)
    t_points = ph.coords(target.data).astype(float)
    own = weights(target.data, target.vertex_groups, ("region.ear-own", "region.tail-own")) > 0.5
    out_ = np.array([target_tree.find_nearest(tuple(p))[3] for p in points]) * MM
    back = np.array([tree.find_nearest(tuple(p))[3] for p in t_points]) * MM
    t_label = label[nearest_index(points, t_points)]
    part = lambda lab: np.array([x.startswith(EAR_TAIL) for x in lab])
    head = lambda lab: np.array([x.startswith(HEAD_BONES) for x in lab])
    body_d, body_b = ~part(label) & ~head(label), ~own & ~part(t_label) & ~head(t_label)
    worst = int(np.argmax(np.where(body_b, back, -1)))
    return {"body": stats(np.concatenate([out_[body_d], back[body_b]])), "bodyDogToTarget": stats(out_[body_d]), "bodyTargetToDog": stats(back[body_b]),
            "bodyMaxAt": [t_label[worst], [round(float(x) * MM) for x in t_points[worst]]],
            "head": stats(np.concatenate([out_[head(label)], back[head(t_label) & ~own]])),
            "heightMm": round(float(t_points[:, 2].max()) * MM)}


def nearest_index(points, at):
    """For each of `at`, the index of the nearest of `points`."""
    tree = kdtree.KDTree(len(points))
    for i, p in enumerate(points):
        tree.insert(p, i)
    tree.balance()
    return np.array([tree.find(tuple(p))[1] for p in at], dtype=int)


def split_crossings(points, quads, is_part):
    """Crossing triangle pairs of a quad surface (each quad split both ways, as ph.self_hits counts), split
    in two: (part into body, every other). A "part into body" pair is one triangle wholly of an ear or the
    tail (`is_part`, per vertex) and one wholly of the rest. Owner, 2026-12-14: "Ear can fold into body
    mesh but it has to have certain thickness": an ear or tail sunk into the head or body is fine, because
    the app's export unions the solid by voxels (D-SELF-2). Every other crossing must stay 0. Also returns
    the bone-free places of the others (mm, rounded) for the report. Pure (BVHTree)."""
    tris = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]], quads[:, [0, 1, 3]], quads[:, [1, 2, 3]]])
    tree = BVHTree.FromPolygons([tuple(p) for p in points], [tuple(t) for t in tris])
    part = is_part[tris].all(1)
    body = (~is_part[tris]).all(1)
    sets = [set(t) for t in tris.tolist()]
    allowed, other, where = 0, 0, []
    for a, b in tree.overlap(tree):
        if a >= b or sets[a] & sets[b]:
            continue
        if (part[a] and body[b]) or (part[b] and body[a]):
            allowed += 1
        else:
            other += 1
            where.append(points[tris[a]].mean(0))
    return allowed, other, where


def count_crossings(low):
    """Crossings of the subdivided dog at rest and at each slider's end: {"rest": n, key: n (only if > 0)}
    counts every crossing that is NOT an ear or the tail sunk into the body (split_crossings), and
    {"partIntoBody": {"rest": n, key: n}} counts those, which are allowed. "restAt": the first places of
    the others at rest, with the bone that holds the nearest vertex.
    Trap: a crossing between an ear and the tail, or an ear and itself, is not allowed: only part into body."""
    mesh = evaluated(low)
    bones = {b.name for b in low.parent.data.bones} if low.parent else set()
    label = np.array(top_bone(mesh, low.vertex_groups, bones))
    quads = np.array([p.vertices[:] for p in mesh.polygons])
    bpy.data.meshes.remove(mesh)
    is_part = np.array([x.startswith(EAR_TAIL) for x in label])

    def now():
        mesh = evaluated(low)
        points = ph.coords(mesh).astype(float)
        bpy.data.meshes.remove(mesh)
        return points, split_crossings(points, quads, is_part)
    points, (allowed, other, where) = now()
    out = {"rest": other, "partIntoBody": {"rest": allowed}}
    if where:
        at = nearest_index(points, where[:200])
        names, counts = np.unique(label[at], return_counts=True)
        out["restAt"] = {str(n): int(c) for n, c in zip(names, counts)}
    for key in low.data.shape_keys.key_blocks[1:]:
        key.value = 1.0
        _, (allowed, other, _) = now()
        key.value = 0.0
        if other:
            out[key.name] = other
        if allowed:
            out["partIntoBody"][key.name] = allowed
    return out


def thinnest(low, height):
    """mm at 80 mm print height through the thinnest place of each thin part (hock, wrist, tail root,
    ears, toes): a ray straight in from each skin point to the far skin. 2nd percentile per part, so
    one grazing ray between two toes is not the answer.
    The ear: earRoot (ear.01's skin) and earFlap (ear.02, ear.03), held to EAR_ROOT_MIN and EAR_FLAP_MIN;
    earGap, the 2nd percentile of how far the flap's skin is from any skin that is not ear (a hanging
    ear's gap to the cheek; EAR_GAP_MIN), skipping flap skin within one root width of the skull, where
    every ear meets it."""
    mesh = evaluated(low)
    tree, points = tri_tree(mesh)
    normals = ph.coords(mesh, "normal").astype(float)
    bones = {b.name for b in low.parent.data.bones}
    label = np.array(top_bone(mesh, low.vertex_groups, bones))
    is_ear = np.array([x.startswith("ear.") for x in label])
    not_ear = [tuple(p.vertices) for p in mesh.polygons if not is_ear[list(p.vertices)].any()]
    bpy.data.meshes.remove(mesh)
    parts = {"hock": ("hind_pastern.",), "wrist": ("front_pastern.",), "tailRoot": ("tail.01", "tail.02"),
             "earRoot": ("ear.01.",), "earFlap": ("ear.02.", "ear.03."), "toes": ("front_paw.", "hind_paw."), "tailTip": ("tail.05",)}
    scale = PRINT_HEIGHT / height                           # mm of print per mm of dog
    out = {}
    for name, prefixes in parts.items():
        idx = np.nonzero([x.startswith(prefixes) for x in label])[0]
        depth = []
        for i in idx:
            hit = tree.ray_cast(tuple(points[i] - normals[i] * 0.01), tuple(-normals[i]), height)
            if hit[0] is not None:
                depth.append(hit[3])
        out[name] = round(float(np.percentile(depth, 2)) * MM * scale, 2) if depth else None
    flap = np.nonzero([x.startswith(("ear.02.", "ear.03.")) for x in label])[0]
    if len(flap) and not_ear:
        head = BVHTree.FromPolygons([tuple(p) for p in points], not_ear)
        root = points[np.nonzero([x.startswith("ear.01.") for x in label])[0]]
        reach = (out["earRoot"] or EAR_ROOT_MIN) / scale     # a root width, in mm of dog
        far_from_root = [i for i in flap if np.linalg.norm(root - points[i], axis=1).min() > reach] if len(root) else list(flap)
        gaps = [head.find_nearest(tuple(points[i]))[3] for i in far_from_root]
        out["earGap"] = round(float(np.percentile(gaps, 2)) * scale, 2) if gaps else None
    return out


# ---- the build ----------------------------------------------------------------------------------

def make_dog(name, force=False, export=True):
    breed_id = k9.breed_folder(name)
    report = {"k9": "make-dog", "breed": name, "id": breed_id, "ok": False}
    units = bpy.context.scene.unit_settings
    if abs(units.scale_length - k9.UNIT_SCALE) > 1e-9:
        raise k9.K9Error(f"the file is not in mm (unit scale {units.scale_length:g}): run blender/to_mm.py on it first (D-UNITS-1).")
    coll = k9.find_dog(name)
    rig = k9.dog_rig(coll)
    body = next(o for o in coll.all_objects if o.type == "MESH" and k9.is_cage(o))
    target = bpy.data.objects.get(name + TARGET)
    if not target:
        raise k9.K9Error(f"'{name}' has no target surface ('{name}{TARGET}' in its Reference collection).")
    if not photos_ready(breed_id):
        raise k9.K9Error(f"'{name}': not all 8 photos are in reference/images/{breed_id}/. The head is shaped from them: wait.")
    if any(md.type == "MULTIRES" for md in body.modifiers):
        if not force:
            raise k9.K9Error(f"'{name}' is already a dog model, which may hold hand edits. Nothing was changed. --force builds it again.")
        cage.swap_smoothing(body, "SUBSURF")
    for key in body.data.shape_keys.key_blocks[1:]:
        key.value = 0.0
    body.active_shape_key_index = 0
    for md in body.modifiers:
        if md.type == "ARMATURE":
            md.show_viewport = False                          # everything below reads the rest shape
    side = TARGET_SIDE.get(breed_id)
    report["targetSymmetry"] = f"side {side} mirrored over" if side else "both sides, the dog the mean of the two"
    head_file = HEAD_GLB.format(breed_id)
    whole = with_head(target, head_file, rig) if os.path.exists(head_file) else target
    report["headTarget"] = os.path.basename(head_file) if whole is not target else "body target's own head"
    sym = symmetric_target(whole, side)                       # every shaping step reads THIS: the dog comes out symmetric
    if whole is not target:
        bpy.data.meshes.remove(whole.data)
    try:
        return build(name, breed_id, report, coll, rig, body, sym, sym if side else target, force, export)
    finally:
        bpy.data.meshes.remove(sym.data)


def build(name, breed_id, report, coll, rig, body, target, leg_target, force, export):
    """make_dog's steps on the symmetric target `target` (see the module docstring). `leg_target`: the one
    split_legs reads (the original target, or the one-side symmetric one): it needs four separate legs,
    and the two-shell symmetric target has eight."""
    target_tree, target_points = tri_tree(target.data)
    height = float(target_points[:, 2].max())
    parts = Parts(breed_id)
    mirror = parts.mirror
    report["earTail"] = parts.source
    legs, cut = split_legs(body, leg_target, height)
    report["legsApart"] = bool(legs)
    to_dog = height / PRINT_HEIGHT                            # mm of dog per mm of an 80 mm print

    before = ph.coords(body.data).astype(float)
    start = symmetrize(before, mirror)
    report["startAsymmetryMm"] = round(float(np.linalg.norm(start - before, axis=1).max()), 2)
    placed, laid = parts.place(start)
    placed = move_legs(placed, legs, cut)
    ears, rest_tree = ear_trees(target, parts, placed)
    report["earsFound"] = sorted(ears)
    least = ear_least(len(parts.ear) - 1, height)
    placed = move_ears(placed, ears, parts, least)
    for rows in (parts.ear, parts.mirror[parts.ear]):          # template or target ear, it must print (the target's mv flap was 0.06 mm)
        placed = thicken_rows(placed, rows[1:], least)
    if parts.source.get("tail") != "target":
        placed = thicken_rings(placed, parts.tail[1:-2], TAIL_PRINT * to_dog)
        placed = thicken_rings(placed, parts.tail[-2:], TAIL_PRINT * to_dog, TAIL_TIP_GROW)   # the tip rings touch no other turn
    hang = ears if parts.source.get("ear") == "target" else {"ear.L": None, "ear.R": None}   # every laid ear hangs off the cheek
    placed, _ = hug_ears(placed, hang, parts, rest_tree, EAR_GAP * to_dog)
    laid_ears = [rows[1:].ravel() for s_, rows in (("L", parts.ear), ("R", parts.mirror[parts.ear])) if f"ear.{s_}" in ears]
    lifts, eyes_at = [], []
    forms = forms_of(body)
    edges = np.array([e.vertices[:] for e in body.data.edges])
    head_w = weights(body.data, body.vertex_groups, HEAD_BONES)
    head_w[weights(body.data, body.vertex_groups, EAR_TAIL) > 0.5] = 0.0     # the laid ears stay on their root ring
    anchors = np.nonzero((head_w > 0.02) & (head_w < 0.3) & (placed[:, 0] > 1e-3))[0][::4]
    anchors = np.concatenate([anchors, parts.root, np.nonzero((head_w > 0.02) & (head_w < 0.3) & (np.abs(placed[:, 0]) <= 1e-3))[0][::4]])
    tags = cage.tags_of(body.data)
    nose_form = np.nonzero(tags == cage.NOSE_DARK)[0]
    nose_form = np.union1d(nose_form, edges[np.isin(edges, nose_form).any(1)].ravel())   # the pad and the ring round it
    placed, report["eyes"] = place_eyes(breed_id, placed, ph.coords(body.data, "normal").astype(float), forms, rest_tree, target_points, height, eyes_at, edges, head_w, anchors, nose_form)
    placed = symmetrize(placed, mirror)
    eye_forms = np.concatenate([np.concatenate(f) for f in forms]) if eyes_at and EYE_RIGID else np.zeros(0, int)
    keep = np.concatenate([parts.locked, eye_forms, nose_form if eyes_at and EYE_RIGID else []] + laid_ears).astype(int)   # nose pad: as the eyes, carried whole
    head = (weights(body.data, body.vertex_groups, HEAD_BONES) > 0.5) & (weights(body.data, body.vertex_groups, EAR_TAIL) < 0.5)
    shaped = conform(body, even_paws(body, placed), rest_tree, keep, legs, head, 0.08 * height)
    for s_, rows, root in (("L", parts.ear, parts.root), ("R", parts.mirror[parts.ear], parts.mirror[parts.root])):
        if f"ear.{s_}" in ears:                              # a laid ear rides with its root ring
            shaped[rows[1:].ravel()] = similarity(placed[root], shaped[root])(placed[rows[1:].ravel()])
    shaped = parts.follow(placed, shaped)
    # hung again off the dog's own conformed skin, which the smooth surface follows (after follow: it moves a template ear)
    shaped, ways = hug_ears(shaped, hang, parts, skin_tree(body, shaped, np.concatenate([parts.ear.ravel(), parts.mirror[parts.ear].ravel()])), EAR_GAP * to_dog)
    if breed_id not in EAR_FROM_PHOTOS:                       # a built ear is never lifted: 3 mm a round for 20 rounds flattened it
        lifts += ways
    shaped, fixed = correct_head(breed_id, shaped)
    shaped = symmetrize(shaped, mirror)
    if breed_id in EAR_FROM_PHOTOS:                           # after symmetrize: its landmarks look for the middle line at X = 0
        shaped = shape_ears(shaped, parts, target, body, rig, breed_id, height)
    if breed_id in PHOTO_TARGET:                              # the target IS the photos: judge only, never pull off it
        quads = np.array([f.vertices[:] for f in body.data.polygons])
        tris = np.concatenate([quads[:, :3], quads[:, [0, 2, 3]]])
        proxy = photo_fit.smoothed(shaped, neighbours_mean(edges, len(shaped)))
        at = model_landmarks(body, rig, parts, shaped)
        seen = photo_fit.measure(photo_fit.load_views(breed_id), proxy, tris, {n: proxy[i].mean(0) for n, i in at.items()})
        report["photoFit"] = [{"judgeOnly": True, "views": {k: [round(v["iou"], 3), round(v["landmarkMm"], 1)] for k, v in seen.items()}}]
    elif os.path.exists(os.path.join(photo_fit.PHOTOS, breed_id, "masks.npz")):   # every photo view, outline and landmarks
        quads = np.array([f.vertices[:] for f in body.data.polygons])
        marks_at = model_landmarks(body, rig, parts, shaped)
        group = lambda names: weights(body.data, body.vertex_groups, names) > 0.5
        lower = group(("forearm.", "front_pastern.", "front_paw.", "shin.", "hind_pastern.", "hind_paw."))
        outward = lower | group(("upper_arm.", "thigh.", "tail.", "ear."))
        ear_sets = [(rows[1:].ravel(), s_) for s_, rows in (("L", parts.ear), ("R", parts.mirror[parts.ear]))]
        shaped, report["photoFit"] = photo_fit.fit(photo_fit.load_views(breed_id), shaped, quads,
                                                   neighbours_mean(edges, len(shaped)), marks_at, mirror, keep, height,
                                                   outline=~lower, outward=outward, ears=ear_sets, warp=marks.warp,
                                                   anchors=np.nonzero((head_w < 0.02) & (shaped[:, 0] >= 0) & ~group(EAR_TAIL))[0][::6])
    set_basis(body, shaped)
    plain = np.zeros(len(shaped), bool)
    plain[keep] = True
    for inside, ring in (forms if eyes_at else []):           # a placed eye gets only its carve: the target there is a blob
        plain[inside] = True
    plain |= fixed
    if "k9.plain" in body.vertex_groups:
        body.vertex_groups.remove(body.vertex_groups["k9.plain"])
    body.vertex_groups.new(name="k9.plain").add([int(i) for i in np.nonzero(plain)[0]], 1.0, "REPLACE")
    _, laid = parts.place(shaped)
    if breed_id in EAR_FROM_PHOTOS:                           # the ear chain along the built ear, root row to tip row, in thirds
        for side, rows in (("L", parts.ear), ("R", parts.mirror[parts.ear])):
            a, b = shaped[rows[1]].mean(0), shaped[rows[-1]].mean(0)
            for i in (1, 2, 3):
                laid[f"ear.0{i}.{side}"] = (a + (i - 1) / 3 * (b - a), a + i / 3 * (b - a))
    move_joints(rig, body, before, shaped, laid)
    symmetrize_rig(rig)
    body.data.use_mirror_x = body.data.use_mirror_topology = True   # the owner edits one side, the other follows (no Mirror modifier: README)
    rig.data.display_type = "STICK"                           # octahedral bones read as fins on the head in Edit Mode (owner, 2026-12-14)
    report["headFixes"] = [f[0] for f in HEAD_FIXES.get(breed_id, [])]
    report["movedMm"] = stats(np.linalg.norm(shaped - before, axis=1) * MM)
    report["base"] = fit_base(body, keep, lifts, mirror)
    report["detail"] = add_detail(body, target_tree, height, eyes_at)
    report["keysTamed"], report["keysStillCrossing"] = tame_keys(body, rider(parts, ears), mirror)
    body.vertex_groups.remove(body.vertex_groups["k9.plain"])   # only the build reads it
    report["ownParts"] = tag_own_parts(body)
    symmetrize_keys(body, mirror)
    symmetrize_weights(body, mirror)
    for md in body.modifiers:
        if md.type == "ARMATURE":
            md.show_viewport = md.show_render = True
    body.display_type, body.hide_render = "TEXTURED", False
    report["distance"] = measure(body, target, target_tree)
    report["crossings"] = count_crossings(body)
    report["thinnestAt80mm"] = thinnest(body, height)
    report["symmetryMm"] = surface_asymmetry(body)
    report["triangles"] = 2 * len(body.data.polygons) * 4 ** LEVELS
    report["gates"] = gates(report)
    bpy.context.preferences.filepaths.save_version = 0       # no .blend1 beside a 50 MB file
    bpy.ops.wm.save_mainfile(compress=True)
    report["check"] = k9.check_dog(coll)
    if export and not k9.errors_of(report["check"]):
        report["glb"] = k9.export_dogs([coll], k9.DEFAULT_OUT)["dogs"][0]["file"]
        with open(os.path.join(os.path.dirname(report["glb"]), "breed.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write("{}\n")                                   # no defaultParts: the dog wears its own ears and tail
    report["ok"] = not k9.errors_of(report["check"]) and not report["gates"]
    report["at"] = datetime.datetime.now().isoformat(timespec="seconds")
    return report


def surface_asymmetry(body):
    """mm: the most a vertex of the exported (subdivided, detailed) surface at rest is off its mirror."""
    mesh = evaluated(body)
    points = ph.coords(mesh).astype(float)
    bpy.data.meshes.remove(mesh)
    tree = kdtree.KDTree(len(points))
    for i, p in enumerate(points):
        tree.insert(p, i)
    tree.balance()
    return round(max(tree.find(tuple(p * FLIP))[2] for p in points), 4)


def gates(report):
    """The per-breed rules a dog must pass, as a list of what failed (empty: passes). Pure: reads the report."""
    failed = []
    crossings = {k: v for k, v in report.get("crossings", {}).items() if isinstance(v, int) and v}
    if crossings:
        failed.append(f"crossings {crossings}")
    thin = report.get("thinnestAt80mm", {})
    for part, least in (("earFlap", EAR_FLAP_MIN), ("earRoot", EAR_ROOT_MIN), ("hock", 1.0), ("wrist", 1.0), ("tailRoot", 1.0),
                        ("tailTip", 1.0), ("toes", 1.0)):
        if thin.get(part) is not None and thin[part] < least:
            failed.append(f"{part} {thin[part]} mm < {least} mm at 80 mm")
    if thin.get("earGap") is not None and thin["earGap"] < EAR_GAP_MIN:
        failed.append(f"earGap {thin['earGap']} mm < {EAR_GAP_MIN} mm at 80 mm")
    if report.get("symmetryMm", 0) > k9.SYMMETRY_TOL:
        failed.append(f"surface asymmetry {report['symmetryMm']} mm > {k9.SYMMETRY_TOL} mm")
    for part in ("body", "head"):                             # the head and ears too: the target is the truth there (2026-12-14)
        d = (report.get("distance") or {}).get(part)
        if d and (d[0] > 0.5 or d[1] > 1.5):
            failed.append(f"{part} distance mean/p95 {d[0]}/{d[1]} mm (limit 0.5/1.5)")
    return failed


def selftest():
    """Guard for the rules that need no dog file: `blender -b --factory-startup --python make_dog.py -- --selftest`.
    Each assert names the rule it holds; a failure exits 1."""
    ear_shape.selftest()                                      # D-EAR-2: ear outline, ring slot order, cup keeps thickness
    t = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    ring = np.stack([np.cos(t) * 4, np.sin(t) * 0.2, np.zeros(8)], 1)     # a flat tail ring 0.4 mm narrow (mm, D-UNITS-1)
    grown = thicken_rings(ring, [np.arange(8)], 3)
    narrow = np.ptp(grown[:, 1])
    assert abs(narrow - TAIL_GROW * 0.4) < 1e-6, f"a tail ring grows at most TAIL_GROW times: {narrow}"
    assert np.allclose(thicken_rings(ring * 20, [np.arange(8)], 3), ring * 20), "a ring wide enough is left alone"
    flap = np.stack([np.cos(t) * 20, np.sin(t) * 0.5, np.zeros(8)], 1)      # an ear row 1 mm thick
    assert abs(np.ptp(thicken_rows(flap, [np.arange(8)], 3)[:, 1]) - 3) < 1e-6, "an ear row is thickened to `least`"
    rows = thicken_rows(np.concatenate([flap, flap + (0, 0, 5)]), [np.arange(8), np.arange(8, 16)], [6, 4])
    assert abs(np.ptp(rows[:8, 1]) - 6) < 1e-6 and abs(np.ptp(rows[8:, 1]) - 4) < 1e-6, "each ear row takes its own least (taper)"
    least = ear_least(5, 400)
    assert abs(least[0] - EAR_ROOT_MIN * ROOT_GAIN * 5 * CAGE_GAIN) < 1e-9 and abs(least[-1] - EAR_FLAP_MIN * 5 * CAGE_GAIN) < 1e-9 and np.all(np.diff(least) <= 0), \
        f"the ear tapers from EAR_ROOT_MIN at the root to EAR_FLAP_MIN, in mm of dog: {least}"
    # symmetry: a lopsided pair and a centre vertex made exact; a kept side wins
    pts = np.array([[10.0, 1, 2], [-12.0, 1.2, 2], [0.3, 5, 5]])
    pair = np.array([1, 0, 2])
    sym = symmetrize(pts, pair)
    assert np.allclose(sym[0], sym[1] * FLIP) and sym[2, 0] == 0 and np.allclose(sym[0], [11, 1.1, 2]), f"mean of both sides: {sym}"
    assert np.allclose(symmetrize(pts, pair, "R")[0], [12, 1.2, 2]), "TARGET_SIDE R: the right side is kept and mirrored"
    assert symmetrize(pts, None) is not None and np.allclose(symmetrize(pts, None), pts), "no mirror: unchanged"
    # gates: the owner's ear rule fails a thin ear, a narrow gap and an off-symmetric surface
    good = {"crossings": {"rest": 0}, "thinnestAt80mm": {"earFlap": 2.6, "earRoot": 4.2, "earGap": 1.2, "hock": 2}, "symmetryMm": 0.001,
            "distance": {"body": [0.3, 1.0, 5]}}
    assert gates(good) == [], gates(good)
    for broken, why in (({"earFlap": 2.4}, "earFlap"), ({"earRoot": 3.9}, "earRoot"), ({"earGap": 0.8}, "earGap")):
        bad = dict(good, thinnestAt80mm=dict(good["thinnestAt80mm"], **broken))
        assert any(f.startswith(why) for f in gates(bad)), f"{why} below the owner's minimum fails the gate"
    assert gates(dict(good, symmetryMm=0.02)), "an off-symmetric surface fails"
    for breed, eye in EYES.items():
        assert set(eye) == {"behind", "above", "width", "out"}, f"EYES[{breed}] has every measure"
        assert 0 < eye["width"] < 0.06 and 0 < eye["out"] < 1, f"EYES[{breed}] is a share, not pixels"
        assert photos_ready(breed), f"EYES[{breed}] was measured only once all {len(VIEWS)} photos existed"
    assert not photos_ready("no-such-breed"), "a breed without photos is not built"
    print("make_dog selftest ok")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    value = lambda flag: args[args.index(flag) + 1] if flag in args else None
    if "--selftest" in args:
        selftest()
        sys.exit(0)
    ph.BLEND = value("--blend") or ph.BLEND
    bpy.ops.wm.open_mainfile(filepath=ph.BLEND)
    if "--ready" in args:
        names = [c.name for c in k9.dog_collections() if photos_ready(k9.breed_folder(c.name))
                 and not any(md.type == "MULTIRES" for o in c.all_objects if o.type == "MESH" for md in o.modifiers)]
    else:
        names = [a for a in args[:1] if not a.startswith("--")]
    ok = bool(names)
    for name in names:
        try:
            out = make_dog(name, "--force" in args, "--no-export" not in args)
        except k9.K9Error as err:
            out = {"k9": "make-dog", "breed": name, "ok": False, "error": str(err)}
        except Exception:
            import traceback
            out = {"k9": "make-dog", "breed": name, "ok": False, "error": traceback.format_exc()}
        ok = ok and out["ok"]
        print(json.dumps(out, default=float))
        if "crossings" in out:
            print("CROSSINGS", {k: v for k, v in out["crossings"].items() if v})
        sys.stdout.flush()
    sys.exit(0 if ok else 1)

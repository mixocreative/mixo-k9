"""PACKAGE R DOG - a per-dog retopo build (retopo_head -> retopo_face -> rig_face_head, D-HEAD-RETOPO, D-FACE-R3)
made into what the K9 export and `npm run package:breed` take (DECISIONS D-PKG-R).

  B = "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup
  B <breed>_r3<tag>.blend --python blender/package_r_dog.py -- "<Breed>" --out <export dir> [--keep-expr]
  then: npm run package:breed -- <export dir>/<folder> --id <id> --title "<Breed> (draft)" --root <test root>

Input: the r3 file (`<Breed>_r2`: body + retopo head + own ears + eyeballs, Multires then Armature on `<Breed>_rig`
whose eye / eyelid bones are the K9 skeleton's own) and, in the same file, the make_dog_v2 body `<Breed>_body`
the r1 cut was made from. Output: `<out>/<folder>/detail.glb` through k9_panel.export_dogs (its check and bake).
Not saved: the .blend is only changed in memory.

What the r2 dog has not got, and where it comes from (the old body supplies it by index when the vertex is one of
its own, by nearest vertex when the head replaced it):
  - skin weights for the body and the head's neck blend: copied; the old jaw, ear, tongue and eye bones on a retopo
    head vertex go to `head` (the mouth is closed, the ears are fused into the head: nothing there may turn alone);
    a vertex the face rig already weights (eyeballs, lids) keeps the rig's weights.
  - the 32 fit keys (`fit.*`): the old key's move at that vertex (inverse distance on the 4 nearest old vertices),
    an eyeball moving as one piece. NOT tamed: crossings at a key's ends are not measured here.
  - region.tail-own (copied) and region.mark.blaze (drawn again by make_base_v2's rule on the new head). region.ear-own.L/.R tags the dog's own ear shells (weight_ears).
  - the coat: a `Col` attribute and one matte material (make_base_v2.add_coat's rule) so the export writes COLOR_0.
Traps:
  - The expression keys (`expr.*`) are left out unless --keep-expr: they were authored on the old head's topology,
    which has no lid cut, so their moves are not the new head's.
  - Group names that are not bones (lid.upper.L ...) stay on the mesh; the glTF export only skins the bones.
"""
import argparse
import json
import os
import sys

import bpy
import numpy as np
from mathutils import kdtree

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import k9_panel as k9  # noqa: E402  (the panel's own check and bake, so the export is the same one a person runs)

EXACT_MM = 0.05            # a dog vertex this close to an old body vertex IS that vertex (the body is kept as cut)
KEY_NEIGHBOURS = 4         # nearest old vertices a moved head vertex averages the key's move over
REGION_REACH_MM = 6.0      # a head vertex takes an old region tag only from an old vertex this near
TO_HEAD = ("jaw", "snout", "ear.", "eye.", "eyelid.", "tongue.")   # old bones a retopo head vertex hands to `head`
COAT, DARK = "#d2b27c", "#17120f"   # make_placeholder_labrador's colours, like every shipped breed


def linear(hexcolour):
    return np.array([((int(hexcolour[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (1, 3, 5)])


def weights_of(obj, names):
    """[{group name: weight}] per vertex, only for the groups in `names`."""
    out = []
    for v in obj.data.vertices:
        out.append({obj.vertex_groups[g.group].name: g.weight for g in v.groups if obj.vertex_groups[g.group].name in names})
    return out


def transfer_skin(dog, old, bones, near, exact):
    """Weights on `dog` from `old`. Input: per dog vertex its nearest old vertex and whether it is an old vertex."""
    old_w = weights_of(old, bones)
    for v in dog.data.vertices:
        if v.groups and any(dog.vertex_groups[g.group].name in bones for g in v.groups):
            continue                               # the face rig's own weights
        w = dict(old_w[near[v.index][0]])
        if not exact[v.index]:
            merged = {}
            for name, value in w.items():
                key = "head" if name.startswith(TO_HEAD) or name == "jaw" else name
                merged[key] = merged.get(key, 0.0) + value
            w = merged
        total = sum(w.values()) or 1.0
        for name, value in w.items():
            group = dog.vertex_groups.get(name) or dog.vertex_groups.new(name=name)
            group.add([v.index], value / total, "REPLACE")


def mirror_map(points):
    """Per vertex the index of its mirror (x -> -x) in the rest dog; the rest dog is symmetric to 0.05 mm."""
    tree = kdtree.KDTree(len(points))
    for i, p in enumerate(points):
        tree.insert(p, i)
    tree.balance()
    return np.array([tree.find((-p[0], p[1], p[2]))[1] for p in points])


def transfer_keys(dog, old, near_k, exact_idx, eyeballs, keep_expr):
    """The old body's fit keys onto the dog; returns the names written. Each move is averaged with its mirror's
    (x flipped): the nearest-vertex lookup is not symmetric on the midline, and the panel's check refuses a key that is."""
    if not dog.data.shape_keys:
        dog.shape_key_add(name="Basis")
    basis = np.array([v.co for v in dog.data.vertices])
    old_keys = old.data.shape_keys.key_blocks
    old_basis = np.array([d.co for d in old_keys[0].data])
    written = []
    mirror = mirror_map(basis)
    flip = np.array([-1.0, 1.0, 1.0])
    for key in old_keys[1:]:
        if not (key.name.startswith("fit.") or (keep_expr and key.name.startswith("expr."))):
            continue
        move = np.array([d.co for d in key.data]) - old_basis
        delta = np.zeros_like(basis)
        for i in range(len(basis)):
            if exact_idx[i] >= 0:
                delta[i] = move[exact_idx[i]]
            else:
                ids, dist = near_k[i]
                w = 1.0 / np.maximum(dist, 1e-3)
                delta[i] = (move[ids] * w[:, None]).sum(0) / w.sum()
        for ball in eyeballs:                      # a ball turns in its socket, it does not stretch
            delta[ball] = delta[ball].mean(0)
        delta = (delta + delta[mirror] * flip) / 2
        new = dog.shape_key_add(name=key.name, from_mix=False)
        new.slider_min, new.slider_max = key.slider_min, key.slider_max
        new.data.foreach_set("co", (basis + delta).ravel())
        written.append(key.name)
    return written


def copy_region(dog, old, name, tree, exact_idx):
    """The old group `name` onto the dog: the vertex's own value where it is an old vertex, else the nearest one's within reach."""
    src = old.vertex_groups.get(name)
    if not src:
        return 0
    value = {}
    for v in old.data.vertices:
        for g in v.groups:
            if g.group == src.index:
                value[v.index] = g.weight
    group = dog.vertex_groups.new(name=name)
    count = 0
    for v in dog.data.vertices:
        if exact_idx[v.index] >= 0:
            w = value.get(exact_idx[v.index], 0.0)
        else:
            _, i, d = tree.find(v.co)
            w = value.get(i, 0.0) if d <= REGION_REACH_MM else 0.0
        if w > 0:
            group.add([v.index], w, "REPLACE")
            count += 1
    return count


def weight_ears(dog, rig):
    """Each own ear (faces of k9_r1_piece 2 = left, 3 = right) is weighted to its chain ear.01-03.<side>, by where the
    vertex lies along the chain (hat functions centred on each bone's middle, so the bend between bones is smooth), and
    tagged region.ear-own.<side> at 1. Why: an ear that rides the head cannot be posed or swapped (D-EAR-3), and the
    app tells an own ear by the skin its chain holds. Trap: the ears are separate shells, so no vertex is shared with
    the head and the old head weights on them are simply cleared first. Returns {side: vertex count}."""
    me = dog.data
    piece = me.attributes["k9_r1_piece"].data
    counts = {}
    for side, number in (("L", 2), ("R", 3)):
        ids = sorted({v for poly in me.polygons if piece[poly.index].value == number for v in poly.vertices})
        bones = [rig.data.bones[f"ear.0{n}.{side}"] for n in (1, 2, 3)]
        heads = [np.array(rig.matrix_world @ b.head_local) for b in bones]
        tails = [np.array(rig.matrix_world @ b.tail_local) for b in bones]
        if np.sign(np.mean([me.vertices[i].co.x for i in ids])) != np.sign(heads[0][0]):
            raise SystemExit(f"weight_ears: piece {number} is not on the {side} side of the dog")
        length = np.array([np.linalg.norm(t - h) for h, t in zip(heads, tails)])
        start = np.concatenate([[0.0], np.cumsum(length)[:-1]])
        mid = start + length / 2
        for i in ids:
            for g in list(me.vertices[i].groups):
                dog.vertex_groups[g.group].remove([i])
            p = np.array(me.vertices[i].co)
            best = None
            for h, t, a, ln in zip(heads, tails, start, length):
                u = np.clip(np.dot(p - h, t - h) / (ln * ln), 0.0, 1.0)
                d = np.linalg.norm(p - (h + u * (t - h)))
                if best is None or d < best[0]:
                    best = (d, a + u * ln)
            hat = np.maximum(0.0, 1.0 - np.abs(best[1] - mid) / np.maximum(length, 1e-6))
            hat = hat if hat.sum() > 0 else (np.arange(3) == np.argmin(np.abs(best[1] - mid))).astype(float)
            for b, w in zip(bones, hat / hat.sum()):
                if w > 0:
                    (dog.vertex_groups.get(b.name) or dog.vertex_groups.new(name=b.name)).add([i], float(w), "REPLACE")
        tag = dog.vertex_groups.new(name=f"region.ear-own.{side}")
        tag.add(ids, 1.0, "REPLACE")
        counts[side] = len(ids)
    return counts


def ramp(v, a, b):
    """0 at a, 1 at b, smooth between (cage_v2.ramp); a may be the larger."""
    t = np.clip((np.asarray(v, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def add_blaze(dog, eyeballs, exact_idx):
    """region.mark.blaze by make_base_v2.add_regions' rule (a strip up the top of the muzzle) on the retopo head: the
    old body's tag cannot be carried (its head is gone and the Labrador's was empty). Head = every vertex that is not an
    old body vertex, less the eyeballs, the lid and socket rings and the ears (face attribute k9_r1_piece 2 / 3)."""
    me = dog.data
    co = np.array([v.co for v in me.vertices])
    normal = np.array([v.normal for v in me.vertices])
    head = np.array([i < 0 for i in exact_idx])
    ear = np.zeros(len(co), bool)
    piece = me.attributes["k9_r1_piece"].data
    for poly in me.polygons:
        if piece[poly.index].value in (2, 3):
            ear[list(poly.vertices)] = True
    skip = {i for ball in eyeballs for i in ball}
    for v in me.vertices:
        if any(dog.vertex_groups[g.group].name.startswith(("lid.", "eye.socket", "eyelid", "eyeball")) for g in v.groups):
            skip.add(v.index)
    head[list(skip)] = False
    head &= ~ear
    eye_y = co[eyeballs[0], 1].mean()
    blaze = head * ramp(np.abs(co[:, 0]), 26.0, 12.0) * ramp(normal[:, 2], 0.0, 0.4) * ramp(co[:, 1], eye_y + 90.0, eye_y + 50.0)
    group = dog.vertex_groups.new(name="region.mark.blaze")
    for i in np.nonzero(blaze > 0.01)[0]:
        group.add([int(i)], float(blaze[i]), "REPLACE")
    return int((blaze > 0.01).sum())


def add_coat(dog):
    """make_base_v2.add_coat's rule: `Col` (linear coat, dark eyeballs) + one matte non-metallic material."""
    rgb = np.tile(linear(COAT), (len(dog.data.vertices), 1))
    for side in "LR":
        group = dog.vertex_groups.get(f"eyeball.{side}")
        for v in dog.data.vertices:
            for g in v.groups:
                if group and g.group == group.index:
                    rgb[v.index] += (linear(DARK) - rgb[v.index]) * g.weight
    attr = dog.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", np.hstack([rgb, np.ones((len(rgb), 1))]).astype(np.float32).ravel())
    dog.data.materials.clear()
    mat = bpy.data.materials.new("K9_coat")
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value, shader.inputs["Metallic"].default_value = 0.72, 0.0
    colour = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    colour.layer_name = "Col"
    mat.node_tree.links.new(colour.outputs["Color"], shader.inputs["Base Color"])
    dog.data.materials.append(mat)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("breed")
    ap.add_argument("--out", required=True)
    ap.add_argument("--keep-expr", action="store_true")
    args = ap.parse_args(argv)
    name = args.breed
    dog, old, rig = (bpy.data.objects[f"{name}_{n}"] for n in ("r2", "body", "rig"))
    bones = {b.name for b in rig.data.bones}

    tree = kdtree.KDTree(len(old.data.vertices))
    for v in old.data.vertices:
        tree.insert(old.data.shape_keys.key_blocks[0].data[v.index].co, v.index)
    tree.balance()
    near, near_k, exact_idx = [], [], []
    for v in dog.data.vertices:
        hits = tree.find_n(v.co, KEY_NEIGHBOURS)
        near.append([hits[0][1]])
        near_k.append((np.array([h[1] for h in hits]), np.array([h[2] for h in hits])))
        exact_idx.append(hits[0][1] if hits[0][2] <= EXACT_MM else -1)
    exact = [i >= 0 for i in exact_idx]

    transfer_skin(dog, old, bones, near, exact)
    eyeballs = []
    for side in "LR":
        group = dog.vertex_groups[f"eyeball.{side}"]
        eyeballs.append([v.index for v in dog.data.vertices if any(g.group == group.index for g in v.groups)])
    keys = transfer_keys(dog, old, near_k, exact_idx, eyeballs, args.keep_expr)
    ears = weight_ears(dog, rig)
    regions = {"region.tail-own": copy_region(dog, old, "region.tail-own", tree, exact_idx),
               "region.mark.blaze": add_blaze(dog, eyeballs, exact_idx),
               "region.ear-own": ears}
    add_coat(dog)

    # the dog is what the panel exports: one collection, `<Breed>_body` and `<Breed>_rig`
    for gone in (old, bpy.data.objects.get(f"{name}_r1")):
        if gone:
            bpy.data.objects.remove(gone)
    dog.name = f"{name}_body"
    coll = bpy.data.collections[name]
    report = k9.export_dogs([coll], args.out)
    out = {"k9": "package-r-dog", "breed": name, "exactBodyVertices": sum(exact), "dogVertices": len(exact), "keys": len(keys),
           "regions": regions, "ok": report["ok"],
           "problems": [(p["level"], p["code"], p["text"][:200]) for d in report["dogs"] for p in d["problems"]],
           "files": [d["file"] for d in report["dogs"]]}
    print("PKGR", json.dumps(out))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])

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
TAIL_PAD_MM = 25.0         # shell_crossings: the tail's allowed part-against-body overlap reaches this far past its socket patch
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


def ear_vertices(dog):
    """Vertex ids of the own ear shells (faces of k9_r1_piece 2 and 3)."""
    piece = dog.data.attributes["k9_r1_piece"].data
    return sorted({v for poly in dog.data.polygons if piece[poly.index].value in (2, 3) for v in poly.vertices})


def old_head_vertices(old):
    """Vertex ids of the old body's head and face pieces (k9_piece 2 and 4)."""
    piece = old.data.attributes["k9_piece"].data
    return sorted({v for poly in old.data.polygons if piece[poly.index].value in (2, 4) for v in poly.vertices})


def head_field(dog, old, basis, move, delta, exact_idx, eyeballs, ears, old_head, seam_only=False):
    """Re-derive the retopo head's part of one key (D-PKG-R round 3). Nearest-vertex moves from a head of another
    topology fold the new head where the key is large (head-size.min, skull-width.min: 6-30 crossings on the Labrador's
    skull behind the eyes). So the head takes ONE affine map fitted to the old head's moves (what these keys do to a
    head: scale, widen, lengthen) plus a residual that is the exact body vertices' mismatch at the neck seam, relaxed
    into the head over the cage's edges (harmonic, 300 sweeps; `seam_only` keeps only that residual). Own ears and eyeballs follow the affine alone (rigid
    for a ball). Changes `delta` in place."""
    ids = np.array(old_head)
    A = np.linalg.lstsq(np.hstack([old_basis_of(old)[ids], np.ones((len(ids), 1))]), move[ids], rcond=None)[0]
    affine = lambda p: np.hstack([p, np.ones((len(p), 1))]) @ A
    skip = set(ears) | {i for ball in eyeballs for i in ball}
    head = np.array([i for i in range(len(basis)) if exact_idx[i] < 0 and i not in skip])
    resid = np.zeros_like(basis)
    fixed = np.array([exact_idx[i] >= 0 for i in range(len(basis))])
    resid[fixed] = delta[fixed] - affine(basis[fixed])
    nbrs = [[] for _ in basis]
    for e in dog.data.edges:
        a, b = e.vertices
        nbrs[a].append(b)
        nbrs[b].append(a)
    is_head = np.zeros(len(basis), bool)
    is_head[head] = True
    resid[is_head] = 0.0
    for _ in range(300):
        new = resid.copy()
        for i in head:
            near = [j for j in nbrs[i] if is_head[j] or fixed[j]]
            if near:
                new[i] = resid[near].mean(0)
        resid = new
    delta[head] = affine(basis[head]) + resid[head]
    delta[list(ears)] = affine(basis[list(ears)])
    for ball in eyeballs:
        delta[ball] = affine(basis[ball].mean(0, keepdims=True))[0]
    if seam_only:   # last resort: the head keeps its own shape, only the neck seam follows the body
        delta[head] = resid[head]
        delta[list(ears)] = 0.0
        for ball in eyeballs:
            delta[ball] = 0.0


def old_basis_of(old):
    return np.array([d.co for d in old.data.shape_keys.key_blocks[0].data])


def transfer_keys(dog, old, near_k, exact_idx, eyeballs, keep_expr, base=None):
    """The old body's fit keys onto the dog; returns the names written. Each move is averaged with its mirror's
    (x flipped): the nearest-vertex lookup is not symmetric on the midline, and the panel's check refuses a key that is."""
    if not dog.data.shape_keys:
        dog.shape_key_add(name="Basis")
    basis = np.array([v.co for v in dog.data.vertices])
    old_keys = old.data.shape_keys.key_blocks
    old_basis = np.array([d.co for d in old_keys[0].data])
    written, how_used = [], {}
    mirror = mirror_map(basis)
    ears, old_head = ear_vertices(dog), old_head_vertices(old)
    flip = np.array([-1.0, 1.0, 1.0])
    for key in old_keys[1:]:
        if not (key.name.startswith("fit.") or (keep_expr and key.name.startswith("expr."))):
            continue
        move = np.array([d.co for d in key.data]) - old_basis
        near = np.zeros_like(basis)
        for i in range(len(basis)):
            if exact_idx[i] >= 0:
                near[i] = move[exact_idx[i]]
            else:
                ids, dist = near_k[i]
                w = 1.0 / np.maximum(dist, 1e-3)
                near[i] = (move[ids] * w[:, None]).sum(0) / w.sum()
        new = dog.shape_key_add(name=key.name, from_mix=False)
        new.slider_min, new.slider_max = key.slider_min, key.slider_max
        # Candidates in order of faithfulness; the first with no new crossings at the key's end wins (the gate).
        used = None
        for how in ("nearest", "field", "seam"):
            delta = near.copy()
            if how != "nearest":
                head_field(dog, old, basis, move, delta, exact_idx, eyeballs, ears, old_head, seam_only=(how == "seam"))
            else:
                for ball in eyeballs:              # a ball turns in its socket, it does not stretch
                    delta[ball] = delta[ball].mean(0)
            delta = (delta + delta[mirror] * flip) / 2
            new.data.foreach_set("co", (basis + delta).ravel())
            if base is None or crossings_at(dog, key.name, base) == 0:
                used = how
                break
        else:
            used = "seam(still crossing)"
        how_used[key.name] = used
        written.append(key.name)
    return written, how_used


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


def shell_crossings(mesh, dog=None):
    """Pairs of evaluated triangles that cut each other and share no vertex, WITHIN one connected shell (the body+head,
    each ear, each eyeball): a shell against another shell is the allowed overlap (D-EAR-1, D-FACE-1). Returns the set of
    (i, j) vertex-sorted pairs so two states of the dog can be compared pair for pair (Multires keeps vertex order).
    With `dog`, a pair inside the tail socket's zone is left out: the tail part sinks into the rump (D-PARTS-3, the
    allowed part-against-body overlap; the rest Labrador has 136 such pairs) and make_dog's own gate leaves it out too."""
    from mathutils.bvhtree import BVHTree
    mesh.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in mesh.loop_triangles])
    parent = list(range(len(mesh.vertices)))

    def root(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v
    for a, b, c in tris:
        parent[root(b)] = root(a)
        parent[root(c)] = root(a)
    shell = np.array([root(v) for v in range(len(parent))])
    pts = [tuple(v.co) for v in mesh.vertices]
    tree = BVHTree.FromPolygons(pts, tris.tolist())
    sets = [set(t) for t in tris.tolist()]
    tail = np.zeros(len(pts), bool)
    if dog is not None:   # the zone of the tail socket patch, padded: shape keys move the rump a little
        group = dog.vertex_groups.get("region.tail-own")
        patch = np.array([v.co for v in dog.data.vertices if any(g.group == group.index for g in v.groups)])
        lo, hi = patch.min(0) - TAIL_PAD_MM, patch.max(0) + TAIL_PAD_MM
        tail = np.array([bool(((np.array(p) > lo) & (np.array(p) < hi)).all()) for p in pts])
    return {(tuple(sorted(tris[i])), tuple(sorted(tris[j]))) for i, j in tree.overlap(tree)
            if i < j and not sets[i] & sets[j] and shell[tris[i][0]] == shell[tris[j][0]]
            and not (tail[tris[i]].any() or tail[tris[j]].any())}


def evaluated_rest(dog, values):
    """The dog's evaluated mesh (Multires, armature off) with each shape key at values[name] (others 0)."""
    keys = dog.data.shape_keys.key_blocks
    for k in keys[1:]:
        k.value = values.get(k.name, 0.0)
    for m in dog.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    return bpy.data.meshes.new_from_object(dog.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)


def crossings_at(dog, name, base):
    """New crossing pairs (against `base`, the rest dog's) with only key `name` at 1."""
    m = evaluated_rest(dog, {name: 1.0})
    n = len(shell_crossings(m, dog) - base)
    bpy.data.meshes.remove(m)
    return n


def key_report(dog, names):
    """Per key at its end (value 1), and all `.min` / all `.max` together: crossing pairs that the rest dog does not
    have. Returns {label: new pair count}; frees what it makes. The rest dog's own pairs (the fitted body's tail root)
    are the baseline, reported as 'rest'."""
    base_mesh = evaluated_rest(dog, {})
    base = shell_crossings(base_mesh, dog)
    bpy.data.meshes.remove(base_mesh)
    out = {"rest": len(base)}
    runs = [(n, {n: 1.0}) for n in names]
    runs += [("ALL.min", {n: 1.0 for n in names if n.endswith(".min")}), ("ALL.max", {n: 1.0 for n in names if n.endswith(".max")})]
    for label, values in runs:
        m = evaluated_rest(dog, values)
        new = shell_crossings(m, dog) - base
        out[label] = len(new)
        if new:   # where: the new pairs' centres along the dog (y; the head is toward -y) and across it
            c = np.array([np.mean([m.vertices[v].co for v in a + b], axis=0) for a, b in new])
            out[label] = [len(new), [round(float(x)) for x in c.min(0)], [round(float(x)) for x in c.max(0)]]
        bpy.data.meshes.remove(m)
    evaluated_rest(dog, {})
    return out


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
    """make_base_v2.add_coat's rule: `Col` (linear coat, dark eyeballs) + one matte non-metallic material. A dog that already
    has a `Col` (mouth_from_cut.py paints the lips, cavity and eyeballs) keeps it."""
    if "Col" not in dog.data.color_attributes:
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
    ap.add_argument("--check-keys", action="store_true", help="count new self-crossings at every key end (slow)")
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
    # the gate needs the dog's regions (the tail zone) and the rest crossings: regions first, keys after
    regions = {"region.tail-own": copy_region(dog, old, "region.tail-own", tree, exact_idx)}
    if not dog.data.shape_keys:
        dog.shape_key_add(name="Basis")
    rest = evaluated_rest(dog, {})
    base = shell_crossings(rest, dog)
    bpy.data.meshes.remove(rest)
    keys, how_used = transfer_keys(dog, old, near_k, exact_idx, eyeballs, args.keep_expr, base)
    ears = weight_ears(dog, rig)
    regions.update({"region.mark.blaze": add_blaze(dog, eyeballs, exact_idx),
               "region.ear-own": ears})
    add_coat(dog)
    crossing_report = key_report(dog, keys) if args.check_keys else None

    # the dog is what the panel exports: one collection, `<Breed>_body` and `<Breed>_rig`
    for gone in (old, bpy.data.objects.get(f"{name}_r1")):
        if gone:
            bpy.data.objects.remove(gone)
    dog.name = f"{name}_body"
    coll = bpy.data.collections[name]
    report = k9.export_dogs([coll], args.out)
    out = {"k9": "package-r-dog", "breed": name, "exactBodyVertices": sum(exact), "dogVertices": len(exact), "keys": len(keys),
           "regions": regions, "ok": report["ok"], "keyCrossings": crossing_report, "keyHead": {k: v for k, v in how_used.items() if v != "nearest"},
           "problems": [(p["level"], p["code"], p["text"][:200]) for d in report["dogs"] for p in d["problems"]],
           "files": [d["file"] for d in report["dogs"]]}
    print("PKGR", json.dumps(out))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])

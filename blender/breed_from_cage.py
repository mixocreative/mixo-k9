"""Makes a new breed from the owner's rigged Dachshund: moves its skeleton to the new breed's joints (read from a raw
Hunyuan mesh, blender/fit/<breed>_joints.json) and carries the skinned cage, eyes, teeth, tongue and shape keys
along by their own weights, so the owner's topology, mouth cut, tail loops, weights and poses all survive.
Then (optional, --fit) pulls the cage onto the raw surface, and re-installs the IK controls.

Run in a Blender started on the owner's startup.blend (no --factory-startup, no file) so units and lights are theirs:
  blender -b --python blender/breed_from_cage.py -- <owner.blend> POSES <joints.json> <Breed> <out.blend> [--fit]

TRAP: the owner's file uses our object names (POSES_rig ...); everything appended is kept by the handle
libraries.load returns, never looked up by name, then renamed to <Breed>_*.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import ik_controls  # noqa: E402


def append_rig(path, prefix, breed):
    """Appends <prefix>_rig, its child meshes and the <prefix>_ actions; renames them to <breed>_*.
    Returns (rig, meshes, actions)."""
    # one load: children appended in a second call would drag in a second copy of their parent rig
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith(f"{prefix}_")]
        dst.actions = [a for a in src.actions if a.startswith(f"{prefix}_")]
    rig = next(o for o in dst.objects if o and o.type == "ARMATURE" and o.name.startswith(f"{prefix}_rig"))
    meshes = [o for o in dst.objects if o and o.type == "MESH"]
    col = bpy.data.collections.new(breed)
    bpy.context.scene.collection.children.link(col)
    for o in [rig] + meshes:
        col.objects.link(o)
    meshes = [o for o in meshes if o.parent == rig]
    for o in [o for o in dst.objects if o and o is not rig and o not in meshes]:
        bpy.data.objects.remove(o)
    rig.name = f"{breed}_rig"
    for o in meshes:
        o.name = o.name.replace(prefix, breed, 1)
    for a in dst.actions:
        a.name = a.name.replace(prefix, breed, 1)
    return rig, meshes, list(dst.actions)


def lowest_point(rig, cage):
    """The posed cage's lowest z, in rig space."""
    bpy.context.view_layer.update()
    ev = cage.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    to_rig = rig.matrix_world.inverted() @ cage.matrix_world
    low = min((to_rig @ v.co).z for v in me.vertices)
    ev.to_mesh_clear()
    return low


def bake_fk(rig, cage, actions):
    """Writes each action's evaluated pose (IK and helpers applied) back as plain FK keys, then removes the IK
    controls and their constraints, so the skeleton can be moved without the controls fighting it.
    Helper (MCH / Copy Transforms) and tail_root constraints stay."""
    bpy.context.view_layer.objects.active = rig
    keep = ("half leg", "half tail")
    poses, world, low = {}, {}, {}
    rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
    for act in actions:
        rig.animation_data.action = act
        if act.slots:
            rig.animation_data.action_slot = act.slots[0]
        for pb in rig.pose.bones:   # TRAP: a face action keys only the jaw; unreset, it kept the last body pose (head to the sky)
            pb.matrix_basis = Matrix()
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        poses[act.name] = {pb.name: rig.convert_space(pose_bone=pb, matrix=pb.matrix, from_space="POSE",
                                                      to_space="LOCAL") for pb in rig.pose.bones}
        world[act.name] = {pb.name: pb.matrix.copy() for pb in rig.pose.bones}
        low[act.name] = lowest_point(rig, cage)
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        for c in list(pb.constraints):
            if c.name not in keep:
                pb.constraints.remove(c)
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in [b for b in rig.data.edit_bones if b.name.startswith("ctrl_")]:
        rig.data.edit_bones.remove(eb)
    bpy.ops.object.mode_set(mode="OBJECT")
    for act in actions:
        name = act.name
        act.name = name + "_old"
        new = bpy.data.actions.new(name)
        new.use_fake_user = True
        rig.animation_data.action = new
        for pb in rig.pose.bones:
            if pb.name not in poses[name]:
                continue
            pb.matrix_basis = poses[name][pb.name]
            for path in ("location", "rotation_quaternion", "scale"):
                pb.keyframe_insert(path, frame=1)
        rig.animation_data.action = None
        bpy.data.actions.remove(act)
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()
    return {"pose": world, "rest": rest, "low": low}


def retarget_poses(rig, cage, old):
    """Re-keys every action on the new rest so each bone turns, in rig space, exactly as the old dog's bone did
    (D = old pose @ old rest^-1, new pose = D @ new rest). Root bones then drop or rise until the lowest point is
    where the old dog's was in that pose (sit, lie down: a scaled drop left longer-legged dogs floating 110+ mm).
    Constrained bones (helpers) are left to their constraints.
    TRAP: the old LOCAL keys compound every rest difference down a chain: on the beagle's up-curled tail and
    straighter legs they twisted the tail into a ribbon and wrecked beg, lie down, scratch and play bow."""
    new_rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
    depth = {b.name: len(b.parent_recursive) for b in rig.data.bones}
    order = sorted((pb for pb in rig.pose.bones if not pb.constraints and pb.name in old["rest"]),
                   key=lambda pb: depth[pb.name])
    for name, posed in old["pose"].items():
        act = bpy.data.actions[name]
        rig.animation_data.action = act
        if act.slots:
            rig.animation_data.action_slot = act.slots[0]
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix()
        for _ in range(3):   # helpers that follow a child (tail_root follows tail.01) settle in a few passes
            for pb in order:
                d = posed[pb.name] @ old["rest"][pb.name].inverted()
                rot = (d @ new_rest[pb.name]).to_3x3().normalized()
                if pb.parent is None:
                    head = new_rest[pb.name].translation + (posed[pb.name].translation
                                                            - old["rest"][pb.name].translation)
                else:
                    pb.matrix_basis = Matrix()
                    bpy.context.view_layer.update()
                    head = pb.matrix.translation   # where the parent chain carries it
                pb.matrix = Matrix.Translation(head) @ rot.to_4x4()
                bpy.context.view_layer.update()
        drop = old["low"][name] - lowest_point(rig, cage)
        for pb in order:
            if pb.parent is None:
                pb.matrix = Matrix.Translation((0, 0, drop)) @ pb.matrix
        for pb in order:
            for path in ("location", "rotation_quaternion", "scale"):
                pb.keyframe_insert(path, frame=1)
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()


def reground(rig, cage, old):
    """After the girth step and the fit changed the skin, raises or lowers each pose's root bones again so its lowest
    point is where the old dog's was (a thicker belly sank lie down 35 mm)."""
    roots = [pb for pb in rig.pose.bones if pb.parent is None and not pb.constraints and pb.name in old["rest"]]
    for name in old["pose"]:
        act = bpy.data.actions[name]
        rig.animation_data.action = act
        if act.slots:
            rig.animation_data.action_slot = act.slots[0]
        bpy.context.scene.frame_set(1)
        drop = old["low"][name] - lowest_point(rig, cage)
        for pb in roots:
            pb.matrix = Matrix.Translation((0, 0, drop)) @ pb.matrix
            bpy.context.view_layer.update()
            pb.keyframe_insert("location", frame=1)
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()


def raw_point(p, spec, frame):
    """A joint in raw units -> rig space (mm)."""
    x, y, z = p
    s = spec["mm_per_unit"]
    return Vector((frame["x0"] + x * s, frame["y0"] + y * s, frame["z0"] + (z - spec["floor_z"]) * s))


def chain_targets(rig, spec, frame):
    """{bone: (new head, new tail)} for every bone named in a chain (legs and ears for both sides)."""
    bones = rig.data.bones
    out = {}
    for chain in spec["chains"].values():
        sides = [""] if "joints" not in chain or chain["joints"][0][0] == 0 else [".L", ".R"]
        if "from" in chain and chain["from"][0] != 0:
            sides = [".L", ".R"]
        for side in sides:
            flip = -1 if side == ".R" else 1
            names = [n + side for n in chain["bones"]]
            if "joints" in chain:
                pts = [raw_point((flip * j[0], j[1], j[2]), spec, frame) for j in chain["joints"]]
            else:   # similarity of the old chain from its first head to its last tail onto the new ends
                a, b = (raw_point((flip * q[0], q[1], q[2]), spec, frame) for q in (chain["from"], chain["to"]))
                oa, ob = bones[names[0]].head_local, bones[names[-1]].tail_local
                rot = (ob - oa).rotation_difference(b - a).to_matrix()
                k = (b - a).length / (ob - oa).length
                old = [bones[n].head_local for n in names] + [ob]
                pts = [a + k * (rot @ (p - oa)) for p in old]
            for i, n in enumerate(names):
                out[n] = (pts[i], pts[i + 1])
    return out


def bone_moves(rig, spec, frame):
    """{bone: 4x4 M} taking each bone's old rest into its new rest. Chain bones aim and stretch onto their targets;
    the head turns and scales as one piece (head -> nose); every other bone follows its parent rigidly."""
    bones = rig.data.bones
    tgt = chain_targets(rig, spec, frame)
    M = {}

    def aim(b, nh, nt, cross=1.0):
        od, nd = b.tail_local - b.head_local, nt - nh
        rot = od.rotation_difference(nd).to_matrix()
        n = nd.normalized()
        stretch = Matrix.Identity(3) * cross + (nd.length / od.length - cross) * Matrix(
            [[n.x * n.x, n.x * n.y, n.x * n.z], [n.y * n.x, n.y * n.y, n.y * n.z], [n.z * n.x, n.z * n.y, n.z * n.z]])
        lin = (stretch @ rot).to_4x4()
        return Matrix.Translation(nh) @ lin @ Matrix.Translation(-b.head_local)

    head = bones["head"]
    # the head (and everything on it but the ears) moves by one affine fitted to matching landmarks, so eyes, ear
    # roots and chin land where this breed has them, not just where a two-point turn would carry the dachshund's
    old_at = {"nose": Vector(spec["_nose_old"]), "eye.L": bones["eye.L"].head_local,
              "ear.01.L": bones["ear.01.L"].head_local, "chin": bones["jaw"].tail_local}
    # TRAP: no "occiput": the head bone starts at the neck joint, not the back of the skull (28 mm off on the beagle)
    src, dst = [], []
    for name, raw in spec["head"].items():
        for flip in ((1, -1) if raw[0] else (1,)):
            o = old_at[name].copy()
            o.x *= flip if name.endswith(".L") else 1
            src.append(list(o) + [1.0])
            dst.append(list(raw_point((flip * raw[0], raw[1], raw[2]), spec, frame)))
    # a blend of the best similarity (Umeyama: one uniform scale, keeps the sculpt's proportions) and the full affine
    # (lands eyes, ears and chin). TRAP: the full affine fits the landmarks closer but stretches the head unevenly against the neck (a crease behind
    # the ears) and pulls the lids open off the eyeballs; the similarity alone leaves the head small and the fit folds
    # the skin behind it onto the bigger skull (both tried 2026-12-17)
    P, Q = np.array(src)[:, :3], np.array(dst)
    pc, qc = P.mean(0), Q.mean(0)
    U, S, Vt = np.linalg.svd((Q - qc).T @ (P - pc))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = U @ D @ Vt
    k = np.trace(np.diag(S) @ D) / ((P - pc) ** 2).sum()
    t = qc - k * R @ pc
    S_ = np.hstack([k * R, t[:, None]])
    Pa = np.hstack([P, np.ones((len(P), 1))])
    F = np.linalg.lstsq(Pa, Q, rcond=None)[0].T   # full affine, 3x4
    A = HEAD_AFFINE * F + (1 - HEAD_AFFINE) * S_
    M_head = Matrix([list(A[0]), list(A[1]), list(A[2]), [0, 0, 0, 1]])
    res = np.linalg.norm(np.array(src) @ A.T - np.array(dst), axis=1)
    spec["_head_err"] = float(res.max())
    print("BREED head landmarks mm", [round(float(r), 1) for r in res])

    def under(b, root):
        while b:
            if b == root:
                return True
            b = b.parent
        return False

    for b in sorted(bones, key=lambda x: len(x.parent_recursive)):
        if b.name in tgt:
            M[b.name] = aim(b, *tgt[b.name])
        elif b == head or (under(b, head) and not b.name.startswith("ear.")):
            M[b.name] = M_head
        elif b.parent:   # rigid follow: where the parent's move puts this head, turned like the parent
            pm = M[b.parent.name]
            lin = pm.to_3x3()
            rot = lin.to_quaternion().to_matrix()   # drop the parent's stretch
            nh = pm @ b.head_local
            M[b.name] = Matrix.Translation(nh) @ rot.to_4x4() @ Matrix.Translation(-b.head_local)
        else:
            M[b.name] = Matrix.Identity(4)
    return M


def vertex_layers(o):
    """Every coordinate set of a mesh: each shape key and the plain vertices.
    TRAP: with shape keys Blender draws the keys, but anything reading mesh.vertices (KD trees, the next step) sees
    the plain positions; moving only the keys left those at the old dog's shape."""
    keys = [k.data for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else []
    return keys + [o.data.vertices]


def deform_meshes(rig, meshes, M):
    """Moves every child mesh vertex (and every shape key) by its weighted bone moves (linear blend skinning)."""
    for o in meshes:
        to_rig = rig.matrix_world.inverted() @ o.matrix_world
        back = to_rig.inverted()
        names = {g.index: g.name for g in o.vertex_groups}
        W = []
        for v in o.data.vertices:
            ws = [(names[e.group], e.weight) for e in v.groups if names[e.group] in M and e.weight > 0]
            s = sum(w for _, w in ws)
            W.append([(n, w / s) for n, w in ws] if s > 0 else [])
        layers = vertex_layers(o)
        for layer in layers:
            for i, item in enumerate(layer):
                if not W[i]:
                    continue
                p = to_rig @ item.co
                q = sum((w * (M[n] @ p) for n, w in W[i]), Vector())
                item.co = back @ q
        o.data.update()


def move_bones(rig, M):
    """Writes the new rest: each bone's head, tail and roll moved by its M."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = rig.data.edit_bones
    # TRAP: writing a connected bone's head drags its parent's tail, so in file order the moves scramble each other
    # (the beagle's tail came out zig-zag). Compute every new position from the untouched rest first, write them
    # disconnected, then reconnect.
    new = {}
    for eb in ebs:
        m = M.get(eb.name)
        if m is not None:
            new[eb.name] = (m @ eb.head, m @ eb.tail, (m.to_3x3() @ eb.z_axis).normalized())
    connected = [eb.name for eb in ebs if eb.use_connect]
    for name in connected:
        ebs[name].use_connect = False
    for name, (head, tail, z) in new.items():
        ebs[name].head, ebs[name].tail = head, tail
        ebs[name].align_roll(z)
    for name in connected:
        ebs[name].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")


def load_raw(spec, rig, frame):
    """Imports the raw breed mesh and places it in rig space on the same frame as the joints. Returns the object."""
    bpy.ops.import_scene.gltf(filepath=spec["raw"])
    raw = next(o for o in bpy.context.selected_objects if o.type == "MESH")
    raw.parent = None
    ys = [v.co.y for v in raw.data.vertices]
    unit = (max(ys) - min(ys)) / 1.995   # TRAP: the importer scales by the scene's units (x1000 in the owner's mm file)
    s = spec["mm_per_unit"]
    raw.rotation_euler = (0, 0, 0)
    raw.scale = (s / unit,) * 3
    raw.location = rig.matrix_world @ Vector((frame["x0"], frame["y0"], frame["z0"] - spec["floor_z"] * s))
    bpy.context.view_layer.update()
    return raw


HEAD_AFFINE = 0.5   # 0 = similarity, 1 = full affine (see bone_moves)
FIT_KEEP = ("head", "snout", "jaw", "tongue.", "ear.", "neck")   # never pulled: the whole head keeps the owner's sculpt, placed by
# the head landmarks. Pulled onto the raw, lids flattened off the eyes and ears crumpled onto the cheeks (2026-12-17)
FIT_STRICT = ("jaw",)   # lips close on the teeth: only near raw surface facing the same way, else they pull in through


GIRTH_SKIP = ("head", "snout", "jaw", "tongue.", "ear.", "eye", "eyelid", "MCH", "breast", "haunch", "tail_root", "root")
# the neck is held out of the surface fit (folds behind the ears) but not out of the girth: a labrador neck is thick


def match_girth(rig, cage, raw):
    """Thickens or thins the cage bone by bone so each body part has the raw dog's girth: per deform bone, the median
    distance of the raw surface from the bone (raw points nearest that bone, beside it) over the cage's; each cage
    vertex then scales away from its bones by its weighted ratio (0.6..2.5). The bone moves only lengthen the old dog,
    and the surface fit cannot inflate a dachshund into a labrador (it stayed skinny, 2026-12-17).
    Head, ears and tongue (FIT_KEEP) stay. Returns {bone: ratio}."""
    to_rig = rig.matrix_world.inverted()
    segs = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in rig.data.bones
            if b.use_deform and not b.name.startswith(GIRTH_SKIP)}
    names = list(segs)
    A = np.array([segs[n][0] for n in names])
    B = np.array([segs[n][1] for n in names])

    def nearest(pts):
        """For each point: (bone index, closest point on that bone, along-share)."""
        ab = B - A
        t = np.clip(((pts[:, None] - A) * ab).sum(2) / (ab * ab).sum(1), 0, 1)
        c = A + t[..., None] * ab
        d = np.linalg.norm(pts[:, None] - c, axis=2)
        i = d.argmin(1)
        return i, c[np.arange(len(pts)), i], t[np.arange(len(pts)), i], d[np.arange(len(pts)), i]

    rm = to_rig @ raw.matrix_world
    rv = raw.data.vertices
    step = max(1, len(rv) // 40000)
    rp = np.array([list(rm @ rv[k].co) for k in range(0, len(rv), step)])
    ri, _, rt, rd = nearest(rp)
    cm = to_rig @ cage.matrix_world
    cp = np.array([list(cm @ v.co) for v in cage.data.vertices])
    ci, _, ct, cd = nearest(cp)
    ratio = {}
    for k, n in enumerate(names):
        r = rd[(ri == k) & (rt > 0.1) & (rt < 0.9)]
        c = cd[(ci == k) & (ct > 0.1) & (ct < 0.9)]
        if len(r) > 20 and len(c) > 4:
            ratio[n] = float(np.clip(np.median(r) / max(np.median(c), 1e-6), 0.6, 2.5))
    gnames = {g.index: g.name for g in cage.vertex_groups}
    back = cm.inverted().to_3x3()
    moves = np.zeros((len(cp), 3))
    for v in cage.data.vertices:
        w = [(e.weight, gnames[e.group]) for e in v.groups if gnames[e.group] in ratio and e.weight > 0]
        tot = sum(x for x, _ in w)
        if tot <= 0:
            continue
        move = np.zeros(3)
        for x, n in w:
            k = names.index(n)
            ab = B[k] - A[k]
            t = np.clip((cp[v.index] - A[k]) @ ab / (ab @ ab), 0, 1)
            c = A[k] + t * ab
            move += x / tot * (cp[v.index] - c) * (ratio[n] - 1)
        moves[v.index] = move * min(1.0, tot)
    keep = np.array([sum(e.weight for e in v.groups if gnames[e.group].startswith(GIRTH_SKIP[:5]))
                     for v in cage.data.vertices])
    free = np.clip(1 - 2 * keep, 0, 1)
    nb = [[] for _ in cage.data.vertices]
    for e in cage.data.edges:
        a, b = e.vertices
        nb[a].append(b)
        nb[b].append(a)
    for _ in range(6):   # fade into the held head over a few rings: a hard edge left a line round the neck
        free = np.minimum(free, np.array([0.5 * free[i] + 0.5 * free[nb[i]].mean() if nb[i] else free[i]
                                          for i in range(len(free))]))
    moves *= free[:, None]
    for layer in vertex_layers(cage):
        for v in cage.data.vertices:
            layer[v.index].co += back @ Vector(moves[v.index])
    cage.data.update()
    return {n: round(r, 2) for n, r in ratio.items()}


def fit_surface(cage, raw, held=None, rounds=8, reach_mm=30.0, smooth=4):
    """Pulls the cage so its SUBDIVIDED surface lies on the raw mesh: each round reads the subdivided position of every
    cage vertex (Blender keeps the cage vertices first in the subdivided mesh), finds the nearest raw point facing the
    same way within reach_mm, smooths those moves over the mesh and applies them to the cage and its shape keys.
    Vertices weighted to FIT_KEEP bones stay, and so do vertices by their held share (0..1, the eyelids). Returns (mean remaining gap in mm, each cage vertex's total move in cage space)."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(raw, dg)
    to_raw = raw.matrix_world.inverted() @ cage.matrix_world
    back = to_raw.inverted().to_3x3()
    n = len(cage.data.vertices)
    keep = np.zeros(n)
    names = {g.index: g.name for g in cage.vertex_groups}
    for v in cage.data.vertices:
        keep[v.index] = sum(e.weight for e in v.groups if names[e.group].startswith(FIT_KEEP))
    free = np.clip(1 - 2 * keep, 0, 1)
    if held is not None:
        free = np.minimum(free, 1 - held)
    strict = np.array([sum(e.weight for e in v.groups if names[e.group].startswith(FIT_STRICT)) > 0.3
                       for v in cage.data.vertices])
    nb = [[] for _ in range(n)]
    for e in cage.data.edges:
        a, b = e.vertices
        nb[a].append(b)
        nb[b].append(a)
    for _ in range(6):   # soften the held edge over a few rings, or held skin cracks away from skin that moved
        free = np.minimum(free, np.array([0.5 * free[i] + 0.5 * free[nb[i]].mean() if nb[i] else free[i]
                                          for i in range(n)]))
    others = [m for m in cage.modifiers if m.type != "SUBSURF"]
    shown = [m.show_viewport for m in others]
    for m in others:
        m.show_viewport = False
    for m in cage.modifiers:
        if m.type == "SUBSURF":
            m.show_viewport, m.levels = True, max(m.levels, m.render_levels)
    gap = 0.0
    total = np.zeros((n, 3))
    for _ in range(rounds):
        dg = bpy.context.evaluated_depsgraph_get()
        me = cage.evaluated_get(dg).to_mesh()
        move = np.zeros((n, 3))
        got = np.zeros(n)
        gaps = []
        for i in range(n):
            p = to_raw @ me.vertices[i].co
            hit, normal, _, dist = tree.find_nearest(p)
            if hit is None:
                continue
            facing = (to_raw.to_3x3() @ me.vertices[i].normal).normalized().dot(normal)
            if dist * raw.scale[0] > (reach_mm / 3 if strict[i] else reach_mm) or facing < (0.8 if strict[i] else 0.3):
                continue
            move[i] = back @ (hit - p)
            got[i] = 1
            gaps.append(dist * raw.scale[0])
        cage.evaluated_get(dg).to_mesh_clear()
        for _ in range(smooth):   # spread the moves so neighbours without a hit follow and no single vertex spikes
            avg = np.array([move[nb[i]].mean(0) if nb[i] else move[i] for i in range(n)])
            move = 0.5 * move + 0.5 * avg
        move *= free[:, None]
        total += move
        for layer in vertex_layers(cage):
            for i, item in enumerate(layer):
                item.co = item.co + Vector(move[i])
        cage.data.update()
        gap = float(np.mean(gaps)) if gaps else 0.0
    for m, s in zip(others, shown):
        m.show_viewport = s
    return gap, total


def eye_zones(cage, meshes):
    """Per eyeball: (mesh, side, how much each cage vertex is held as eyelid: 1 within 1.3 eyeball radii, fading to 0
    at 2.2). TRAP: the owner's lids are weighted to the head, not to eye bones, so they are found by distance."""
    cage_pts = np.array([list(cage.matrix_world @ v.co) for v in cage.data.vertices])
    zones = []
    for o in meshes:
        side = next((g.name[-2:] for g in o.vertex_groups if g.name.startswith("eye.")), None)
        if o is cage or side is None:
            continue
        pts = np.array([list(o.matrix_world @ v.co) for v in o.data.vertices])
        centre = pts.mean(0)
        r = np.linalg.norm(pts - centre, axis=1).max()
        d = np.linalg.norm(cage_pts - centre, axis=1)
        zones.append((o, side, np.clip((2.2 * r - d) / (0.9 * r), 0, 1)))
    return zones


def settle_eyes(rig, cage, zones, total):
    """Each eye (eyeball, its held eyelid skin, eye and eyelid bones) moves by the mean surface-fit move of the free
    skin just around its lids, so the eye sits where the new head surface is and keeps the owner's lids."""
    to_world = cage.matrix_world.to_3x3()
    moves = {}
    for o, side, held in zones:
        near = (held == 0)
        cage_pts = np.array([list(cage.matrix_world @ v.co) for v in cage.data.vertices])
        centre = np.array([list(o.matrix_world @ v.co) for v in o.data.vertices]).mean(0)
        dist = np.linalg.norm(cage_pts - centre, axis=1)
        band = near & (dist < np.sort(dist[near])[min(24, near.sum() - 1)] + 1e-6)   # the closest free skin
        mv_local = Vector(total[band].mean(0))
        for layer in vertex_layers(cage):
            for i in np.nonzero(held)[0]:
                layer[int(i)].co += mv_local * float(held[i])
        mv = to_world @ mv_local
        d = o.matrix_world.inverted().to_3x3() @ mv
        for v in o.data.vertices:
            v.co += d
        o.data.update()
        moves[side] = rig.matrix_world.inverted().to_3x3() @ mv
    cage.data.update()
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in rig.data.edit_bones:
        side = eb.name[-2:]
        if side in moves and eb.name.startswith(("eye.", "eyelid.")):
            eb.head += moves[side]
            eb.tail += moves[side]
    bpy.ops.object.mode_set(mode="OBJECT")
    return {k: round(v.length, 1) for k, v in moves.items()}


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    src, prefix, joints, breed, out = args[:5]
    spec = json.load(open(joints, encoding="utf-8"))
    rig, meshes, actions = append_rig(src, prefix, breed)
    cage = next(o for o in meshes if o.name.startswith(f"{breed}_cage"))
    spec["_nose_old"] = list(min((rig.matrix_world.inverted() @ cage.matrix_world @ v.co for v in cage.data.vertices),
                                 key=lambda p: p.y))
    old_poses = bake_fk(rig, cage, actions)
    bones = rig.data.bones
    s = spec["mm_per_unit"]
    mid_old = (bones["spine.01"].head_local.y + bones["spine.04"].tail_local.y) / 2
    sp = spec["chains"]["spine"]
    frame = {"x0": 0.0, "y0": mid_old - s * (sp["from"][1] + sp["to"][1]) / 2, "z0": bones["root"].head_local.z}
    M = bone_moves(rig, spec, frame)
    deform_meshes(rig, meshes, M)
    move_bones(rig, M)
    retarget_poses(rig, cage, old_poses)
    if "--fit" in args:
        raw = load_raw(spec, rig, frame)
        print("BREED girth", match_girth(rig, cage, raw))
        zones = eye_zones(cage, meshes)
        held = np.max([z[2] for z in zones], axis=0) if zones else None
        gap, total = fit_surface(cage, raw, held, rounds=12, reach_mm=30.0 * max(1.0, spec["mm_per_unit"] / 270))   # reach grows with the dog; teeth and tongue stay on their bones (placed by the head landmarks)
        print("BREED eyes moved mm", settle_eyes(rig, cage, zones, total))
        print("BREED fit gap mm", round(gap, 2))
        bpy.data.objects.remove(raw)
        reground(rig, cage, old_poses)
    report = ik_controls.install(rig, f"{breed}_pose_")
    print("BREED", {"head_fit_mm": round(spec["_head_err"], 1), "rig": rig.name, "meshes": [o.name for o in meshes], "actions": len(actions), "ik": report})
    bpy.ops.wm.save_as_mainfile(filepath=out)


if __name__ == "__main__":
    main()

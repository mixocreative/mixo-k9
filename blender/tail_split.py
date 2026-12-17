"""Doubles a hand-built dog's tail: splits every tail bone after tail.01 in two and adds an edge loop between each
pair of tail rings, so a curly or swishing tail bends smoothly (owner, 2026-12-17: "more bone in tail ... cut loops").

Run on the owner's .blend with each rig/cage pair to change; the file is saved in place (make a backup first):
  blender -b dachshund.blend --python blender/tail_split.py -- POSES_rig POSES_cage POSES_ [RIGGED_rig Dachshund_cage - ...]
(rig, cage, action prefix; '-' for a rig with no actions)

Per pair it: splits tail.02..tail.NN at their midpoints and renumbers the chain tail.01..tail.MM; turns each split
bone's pose keys into two half turns (same curve for a one-axis bend) in the rig's actions (by prefix); moves the tail IK
to the new last bone with the longer chain; cuts one loop between neighbouring tail rings (shape keys and weights are
interpolated); and shares each vertex's old tail.02+ weight over the new bones by its place along the tail.
tail.01 (with tail_root and the fix_tail_sit driver on it) is left exactly as it was.

TRAP: the 22-breed master skeleton (k9_panel, make_dog) still has five tail bones; this is for hand-built dogs only.
"""
import re
import sys

import bmesh
import bpy
from mathutils import Quaternion

TAIL = re.compile(r"tail\.\d\d$")


def tail_chain(rig):
    """tail.01, tail.02, ... in chain order (names sort in order: two digits)."""
    return sorted((b.name for b in rig.data.bones if TAIL.match(b.name)))


def channelbags(action):
    """Every fcurve container of a (Blender 4.4+ layered) action."""
    for layer in action.layers:
        for strip in layer.strips:
            yield from strip.channelbags


def split_bones(rig):
    """Splits each tail bone after the first at its midpoint. Returns [(old, second_half)] in chain order, with the
    second halves named '<old>_b' until renumber(). Side effect: edits the armature."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    pairs = []
    for name in tail_chain(rig)[1:]:
        old = eb[name]
        kids = [k for k in old.children]
        half = eb.new(f"{name}_b")
        half.head, half.tail, half.roll = (old.head + old.tail) / 2, old.tail.copy(), old.roll
        old.tail = half.head.copy()
        half.parent, half.use_connect = old, True
        half.use_deform = old.use_deform
        for k in kids:
            k.parent = half
        pairs.append((name, half.name))
    bpy.ops.object.mode_set(mode="OBJECT")
    for name, half in pairs:   # collections are kept on Bone, not EditBone, in object mode
        for col in rig.data.bones[name].collections:
            col.assign(rig.data.bones[half])
    return pairs


def rig_actions(prefix):
    """The actions of one rig. TRAP: not all of bpy.data.actions: another rig's poses use the same bone names, and
    a second pass would halve or rename its keys again."""
    return [a for a in bpy.data.actions if prefix != "-" and a.name.startswith(prefix)]


def halve_keys(pairs, actions):
    """In each given action that keys a split bone, gives both halves half its turn. Side effect: rewrites the keys."""
    for action in actions:
        for bag in channelbags(action):
            for name, half in pairs:
                path = f'pose.bones["{name}"].rotation_quaternion'
                curves = [bag.fcurves.find(path, index=i) for i in range(4)]
                if not all(curves):
                    continue
                new = [bag.fcurves.new(f'pose.bones["{half}"].rotation_quaternion', index=i) for i in range(4)]
                for k in range(len(curves[0].keyframe_points)):
                    frame = curves[0].keyframe_points[k].co.x
                    q = Quaternion([c.keyframe_points[k].co.y for c in curves])
                    h = Quaternion().slerp(q, 0.5)
                    for i in range(4):
                        curves[i].keyframe_points[k].co.y = h[i]
                        new[i].keyframe_points.insert(frame, h[i], options={"FAST"})
                for c in curves + new:
                    c.update()


def move_ik(rig, chain):
    """Puts the tail IK (if any) on the new last bone with a chain over the whole tail."""
    for name in chain:
        for c in list(rig.pose.bones[name].constraints):
            if c.type != "IK":
                continue
            last = rig.pose.bones[chain[-1]]
            ik = last.constraints.new("IK")
            for attr in ("name", "target", "subtarget", "pole_target", "pole_subtarget", "pole_angle",
                         "use_tail", "use_stretch", "iterations", "influence"):
                setattr(ik, attr, getattr(c, attr))
            ik.chain_count = len(chain)
            rig.pose.bones[name].constraints.remove(c)


def renumber(rig, cages, actions):
    """Renames the chain tail.01..tail.NN in order, in bones, vertex groups and every action path."""
    order = []
    b = rig.data.bones[tail_chain(rig)[0]]
    while b:
        order.append(b.name)
        b = next((k for k in b.children if k.name.startswith("tail.")), None)
    final = {old: f"tail.{i:02d}" for i, old in enumerate(order, 1)}
    for step in ({o: f"_tmp{i}" for i, o in enumerate(order)}, {f"_tmp{i}": final[o] for i, o in enumerate(order)}):
        for old, new in step.items():
            rig.data.bones[old].name = new
            for cage in cages:
                if old in cage.vertex_groups:
                    cage.vertex_groups[old].name = new
            for action in actions:
                for bag in channelbags(action):
                    for fc in bag.fcurves:
                        if f'["{old}"]' in fc.data_path:
                            fc.data_path = fc.data_path.replace(f'["{old}"]', f'["{new}"]')
                    for g in bag.groups:
                        if g.name == old:
                            g.name = new
    return [final[o] for o in order]


def chain_place(rig, co, chain):
    """Where a rest-space point sits along the chain, in bones (0 = tail.01 head, 1 = tail.02 head, ...)."""
    best = None
    for k, name in enumerate(chain):
        b = rig.data.bones[name]
        h, d = b.head_local, b.tail_local - b.head_local
        s = max(0.0, min(1.0, (co - h).dot(d) / d.length_squared))
        dist = (h + d * s - co).length
        if best is None or dist < best[0]:
            best = (dist, k + s)
    return best[1]


def cut_loops(cage, rig, chain):
    """Adds one edge loop between each pair of tail rings: splits every edge that runs along the tail (both ends
    mostly tail-weighted, past the root). Shape keys and weights are interpolated by bmesh. Returns new vertex count."""
    gi = {g.name: g.index for g in cage.vertex_groups}
    tail_groups = {gi[n] for n in chain if n in gi}
    to_rig = rig.matrix_world.inverted() @ cage.matrix_world
    bm = bmesh.new()
    bm.from_mesh(cage.data)
    deform = bm.verts.layers.deform.verify()

    def tailish(v):
        return sum(w for g, w in v[deform].items() if g in tail_groups) > 0.5

    def place(v):
        return chain_place(rig, to_rig @ v.co, chain)

    def along(e):
        a, b = e.verts
        if not (tailish(a) and tailish(b)):
            return False
        pa, pb = place(a), place(b)
        if min(pa, pb) < 0.5 or max(pa, pb) > len(chain) - 0.15:   # keep the root blend and the tip cap as built
            return False
        return abs(pa - pb) * 40.0 > 0.6 * e.calc_length()   # place difference in bones -> rough mm: along, not around

    def ring(seed):
        """The edge ring through seed (quad to opposite edge, both ways), or None if it leaves the tail or meets a
        non-quad: such a ring would not close into a clean loop."""
        found, todo = {seed}, [(seed, f) for f in seed.link_faces]
        while todo:
            e, f = todo.pop()
            if len(f.verts) != 4:
                return None
            nxt = next(x for x in f.edges if not set(x.verts) & set(e.verts))
            if nxt in found:
                continue
            if not along(nxt):
                return None
            found.add(nxt)
            todo += [(nxt, g) for g in nxt.link_faces if g is not f]
        return found

    edges, seen = set(), set()
    for e in bm.edges:
        if e in seen or not along(e):
            continue
        r = ring(e)
        seen |= r or {e}
        if r:
            edges |= r
    edges = list(edges)
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
    bm.to_mesh(cage.data)
    bm.free()
    cage.data.update()
    return len(cage.data.vertices), len(edges)


def share_weights(cage, rig, pairs, chain):
    """Each vertex's weight on the split bones (old names, before renumber) is shared over the 2x as many new bones
    as tent functions centred on each new bone's middle, by the vertex's place along the tail. Other weights stay."""
    names = [n for p in pairs for n in p]   # chain order after tail.01
    for n in names:
        if n not in cage.vertex_groups:
            cage.vertex_groups.new(name=n)
    gi = {n: cage.vertex_groups[n].index for n in names}
    to_rig = rig.matrix_world.inverted() @ cage.matrix_world
    centres = [chain.index(n) + 0.5 for n in names]
    for v in cage.data.vertices:
        total = sum(e.weight for e in v.groups if e.group in gi.values())
        if total <= 0:
            continue
        p = chain_place(rig, to_rig @ v.co, chain)
        share = {}
        if p <= centres[0]:
            share[names[0]] = 1.0
        elif p >= centres[-1]:
            share[names[-1]] = 1.0
        else:
            k = max(i for i, c in enumerate(centres) if c <= p)
            t = (p - centres[k]) / (centres[k + 1] - centres[k])
            share = {names[k]: 1 - t, names[k + 1]: t}
        for n in names:
            cage.vertex_groups[n].remove([v.index])
        for n, s in share.items():
            if s * total > 1e-4:
                cage.vertex_groups[n].add([v.index], s * total, "REPLACE")


def split_tail(rig, cage, prefix):
    """The whole job for one rig/cage pair. Returns a short report."""
    pairs = split_bones(rig)
    chain = [n for p in [(tail_chain(rig)[0],)] + pairs for n in p]
    actions = rig_actions(prefix)
    halve_keys(pairs, actions)
    verts, cut = cut_loops(cage, rig, chain)
    share_weights(cage, rig, pairs, chain)
    final = renumber(rig, [cage], actions)
    move_ik(rig, final)
    return {"rig": rig.name, "actions": len(actions), "bones": final, "vertices": verts, "edges_cut": cut}


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    for rig_name, cage_name, prefix in zip(args[0::3], args[1::3], args[2::3]):
        print("TAIL_SPLIT", split_tail(bpy.data.objects[rig_name], bpy.data.objects[cage_name], prefix))
    bpy.ops.wm.save_mainfile()

"""Teeth, tongue and jaw weights inside a hand-cut mouth cavity (the owner's cage: a closed slot with roof and floor).

The cavity is mapped by rays cast down through the muzzle: going down, the roof is crossed out of flesh (its normal
faces down) and the floor into flesh (normal up), so a down-then-up pair of hits with air between is the mouth. That map
gives the slot's half-width at each depth (y), and so the dental arch and the tongue's width.

Teeth are low-poly all-quad tapered boxes (base, middle and tip rings) along an arch inset from the slot's rim: upper teeth
hang from the roof, lower teeth stand on the floor a little inside them, each base sunk into the gum. A real dog's teeth
are longer than this closed slot is tall, so the upper teeth's tips go into the lower lip's flesh (hidden while the mouth
is shut, shown when it opens), as in any rigged mouth. A tooth is shortened until none of it shows through the skin
(TRAP: inside the flesh or in the mouth's air both count as hidden; checked by ray parity and the cavity test).
The tongue is an all-quad tube on the floor, carried by tongue.01 (root) to tongue.04 (tip), which are moved onto it.
The skin's mouth weights are then split at the slot's middle: below to `jaw`, above to head/snout, none on the tongue\n(TRAP: bone heat had put jaw and tongue weight on the roof as well as the floor, so the mouth could not open).

  blender -b --factory-startup <eyes.blend> --python blender/mouth_parts.py -- "<Breed>" <out.blend>
Prints one JSON line (MOUTH_PARTS). Objects made: <Breed>_teeth.upper, <Breed>_teeth.lower, <Breed>_tongue.
"""
import importlib.util
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

_spec = importlib.util.spec_from_file_location("rig_handwork", os.path.join(os.path.dirname(os.path.abspath(__file__)), "rig_handwork.py"))
RIG = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RIG)

GRID_MM = 1.5            # cavity map step (x and y)
GAP_MAX_MM = 15.0        # a roof/floor pair further apart than this is not the mouth (e.g. a nostril)
UPPER_INSET_MM = 4.0     # upper teeth row this far inside the lip line (the slot's rim)
LOWER_INSET_MM = 6.5     # lower teeth row: inside the upper row, as in a scissor bite
SINK_MM = 1.5            # tooth base sunk this far into the gum
ARCH_SHARE = 0.9         # the teeth fill at most this share of the arch's length (they are scaled down to fit)
# (kind, width, height) mm from the front, one side; a medium dog's crowns (incisors 3, canine 9-10, premolars, molars)
UPPER = [("i", 3, 3.5)] * 3 + [("c", 5, 10)] + [("p", 5, 3), ("p", 6, 4), ("p", 7, 5), ("p", 9, 6), ("m", 8, 4), ("m", 5, 3)]
LOWER = [("i", 3, 3)] * 3 + [("c", 5, 9)] + [("p", 4, 3), ("p", 5, 4), ("p", 6, 4), ("p", 7, 5), ("m", 10, 5), ("m", 6, 4), ("m", 4, 3)]
TONGUE_SHARE = 0.55      # tongue half-width = this share of the slot's half-width (it lies between the lower rows)
TONGUE_STEP_MM = 6.0
TONGUE_BEHIND_MM = 5.0   # the tip rests this far behind the lower incisors (at 6 mm from the slot's front it stuck out)
TONGUE_THICK_MM = 12.0   # printable thickness (owner, 2026-12-17: 'tongue should thicker or it wont print'); with the
                         # mouth shut it runs up into the head's solid, unseen, and a print unions it
SURFACE_BLEND_MM = 4.0   # the jaw's share fades in over this much difference in surface distance to the chin and to the nose
JAW_FRONT_INSET_MM = 2.0 # the arch starts this far behind the lower lip's front
THROAT_MM = 60.0         # nothing further behind the jaw hinge than this is looked at
JAW_REACH_EXTRA_MM = 25.0  # the jaw pulls skin up to its own length plus this, along the surface from the chin...
JAW_REACH_FADE_MM = 45.0   # ...fading over this. TRAP: the Dachshund's chest juts forward level with the hinge; a y cut
                           # re-split it onto head/jaw and an open mouth punched it in by 26 mm (owner, 2026-12-17)


class Cavity:
    """Roof and floor heights of the mouth slot on a grid of (x >= 0, y), from rays cast down through the evaluated cage."""

    def __init__(self, cage, y0, y1, z_line):
        dg = bpy.context.evaluated_depsgraph_get()
        self.bvh, self.top = BVHTree.FromObject(cage, dg), max((cage.matrix_world @ Vector(c)).z for c in cage.bound_box) + 5
        self.cells = {}
        y = y0
        while y <= y1:
            x = 0.0
            while x < 60:
                pair = self.gap(x, y, z_line(y))
                if pair is None:
                    break                       # the slot is contiguous from the midline out to its rim
                self.cells[(round(x / GRID_MM), round(y / GRID_MM))] = pair
                x += GRID_MM
            y += GRID_MM

    def hits(self, x, y):
        o, d, out = Vector((x, y, self.top)), Vector((0, 0, -1)), []
        while True:
            loc, nor, _, _ = self.bvh.ray_cast(o, d)
            if loc is None:
                return out
            out.append((loc.z, nor.z))
            o = loc + d * 0.01

    def gap(self, x, y, z_ref):
        """(roof, floor) of the air pair nearest z_ref at (x, y), or None."""
        h = self.hits(x, y)
        # air between (roof faces down, floor up), or the lips overlapping (the owner's lower lip rides over the upper's inside
        # from ~9 mm off the midline): both are the slot. TRAP: air alone ended the arch at +-7 mm and crowded the teeth.
        pairs = [(a[0], b[0]) for a, b in zip(h, h[1:]) if a[1] * b[1] < 0 and a[0] - b[0] < GAP_MAX_MM]
        return min(pairs, key=lambda p: abs((p[0] + p[1]) / 2 - z_ref)) if pairs else None

    def half_width(self):
        """{y: half-width} of the slot, y in mm."""
        hw = {}
        for (i, j) in self.cells:
            hw[j * GRID_MM] = max(hw.get(j * GRID_MM, 0.0), i * GRID_MM)
        return dict(sorted(hw.items()))

    def cell(self, x, y, reach=3):
        """(roof, floor) at the mapped point nearest (x, y) within `reach` cells, or None (the map has pinholes)."""
        i0, j0 = round(abs(x) / GRID_MM), round(y / GRID_MM)
        near = [(abs(i - i0) + abs(j - j0), (i, j)) for i in range(i0 - reach, i0 + reach + 1)
                for j in range(j0 - reach, j0 + reach + 1) if (i, j) in self.cells]
        return self.cells[min(near)[1]] if near else None

    def hidden(self, p, hw):
        """True when p cannot be seen from outside: inside the lip line (x < the slot's half-width there) and between the
        top and bottom skin of the muzzle. TRAP: a crossing-count (parity) test breaks where the owner's lips overlap."""
        w = hw[min(hw, key=lambda y: abs(y - p.y))]
        h = self.hits(abs(p.x), p.y)
        return abs(p.x) < w - 0.5 and len(h) >= 2 and h[-1][0] + 1.0 < p.z < h[0][0] - 1.0


def arch(hw, inset):
    """Points (x, y) of the dental arch `inset` mm inside the slot's rim, from the front midline backward, with arc length."""
    rim = [Vector((0.0, min(hw)))] + [Vector((w, y)) for y, w in hw.items() if w > 0]
    centre = Vector((0.0, sum(hw) / len(hw)))
    pts = []
    for k, p in enumerate(rim):
        a, b = rim[max(k - 1, 0)], rim[min(k + 1, len(rim) - 1)]
        t = (b - a).normalized()
        n = Vector((-t.y, t.x))
        if n.dot(centre - p) < 0:
            n = -n
        q = p + n * inset
        pts.append(Vector((max(q.x, 0.0), q.y)))
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + (b - a).length)
    return pts, s


def at_length(pts, s, target):
    """(point, unit tangent) on the polyline at arc length `target`."""
    for k in range(1, len(s)):
        if s[k] >= target or k == len(s) - 1:
            f = 0 if s[k] == s[k - 1] else min(1.0, (target - s[k - 1]) / (s[k] - s[k - 1]))
            return pts[k - 1].lerp(pts[k], f), (pts[k] - pts[k - 1]).normalized()


def tooth(base, tangent, inward, w, h, down, canine):
    """8+4 verts, 10 quads: a tapered box from `base` (in the gum) toward the tip, `down` for an upper tooth."""
    d = 0.65 * w
    rings = [(0.0, 1.0), (0.55, 0.85), (1.0, 0.2 if canine else 0.35)]
    verts = []
    for f, sc in rings:
        c = base + Vector((0, 0, -h if down else h)) * f
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append(c + tangent * (a * w * sc / 2) + inward * (b * d * sc / 2))
    faces = [(r * 4 + i, r * 4 + (i + 1) % 4, (r + 1) * 4 + (i + 1) % 4, (r + 1) * 4 + i) for r in (0, 1) for i in range(4)]
    faces += [(3, 2, 1, 0), (8, 9, 10, 11)]
    return verts, faces


def build_row(cav, hw, pts, s, table, upper):
    """Teeth of one row (+x side and its mirror); returns (verts, faces, shortened count)."""
    total = sum(w for _, w, _ in table) + 0.5 * len(table)
    scale = min(1.0, ARCH_SHARE * s[-1] / total)
    verts, faces, short, pos = [], [], 0, 0.5 * scale
    for kind, w, h in table:
        w, h = w * scale, h * scale
        p, t = at_length(pts, s, pos + w / 2)
        pos += w + 0.5 * scale
        pair = cav.cell(p.x, p.y)
        if pair is None:
            continue
        roof, floor = pair
        tangent = Vector((t.x, t.y, 0)).normalized()
        inward = Vector((-t.y, t.x, 0)).normalized()
        if inward.x > 0:
            inward = -inward
        base = Vector((p.x, p.y, roof + SINK_MM if upper else floor - SINK_MM))
        while True:
            v, f = tooth(base, tangent, inward, w, h + SINK_MM, upper, kind == "c")
            if all(cav.hidden(q, hw) for q in v) or h < 1.0:
                break
            h *= 0.85
            short += 1
        for mirror in (1, -1):
            o = len(verts)
            verts += [Vector((q.x * mirror, q.y, q.z)) for q in v]
            faces += [tuple(o + i for i in (ff if mirror == 1 else ff[::-1])) for ff in f]
    return verts, faces, short


def build_tongue(cav, hw):
    """All-quad tube on the floor: rings of 8 from tip to root, capped by 3 quads at each end. Returns verts, faces, ys."""
    ys = [y for y in hw if hw[y] > 0]
    y_tip, y_root = ys[0] + LOWER_INSET_MM + TONGUE_BEHIND_MM, ys[-1] - 2.0   # tip behind the lower incisors
    n = max(3, int((y_root - y_tip) / TONGUE_STEP_MM) + 1)
    verts, rings = [], []
    for k in range(n):
        y = y_tip + (y_root - y_tip) * k / (n - 1)
        w = TONGUE_SHARE * hw[min(hw, key=lambda yy: abs(yy - y))] * (0.6 if k == 0 else 1.0)
        pair = cav.cell(0.0, y)
        if pair is None:
            continue
        roof, floor = pair
        bottom, top = floor - 0.5, floor + TONGUE_THICK_MM
        zc, rz = (top + bottom) / 2, max(top - bottom, 0.8) / 2
        rings.append(y)
        for a in range(8):
            ang = math.pi * 2 * a / 8
            verts.append(Vector((w * math.cos(ang), y, zc + rz * math.sin(ang))))
    m = len(rings)
    faces = [(r * 8 + a, r * 8 + (a + 1) % 8, (r + 1) * 8 + (a + 1) % 8, (r + 1) * 8 + a) for r in range(m - 1) for a in range(8)]
    for r, flip in ((0, True), (m - 1, False)):
        o = r * 8
        cap = [(o, o + 1, o + 2, o + 3), (o, o + 3, o + 4, o + 7), (o + 4, o + 5, o + 6, o + 7)]
        faces += [c[::-1] if flip else c for c in cap]
    return verts, faces, rings


def split_jaw(cage, rig, hinge):
    """Give the lower jaw its skin: a vertex is jaw when it is nearer the chin than the nose along the surface (the slot
    splits the skin, so the lips fall on the right side; TRAP: a level cut at the mouth line put the owner's overhanging
    upper lip on the jaw and it tore into a spike, and a line behind the mouth corner tore the throat).
    In front of the hinge the vertex's whole weight is re-split: jaw, and head/snout keeping their ratio; none to the
    tongue or neck or shoulders (TRAP: bone heat had put ~0.1 of neck.02 and both scapulae on the muzzle) - but only on a
    vertex the head already owns; elsewhere the jaw's share is taken evenly from its bones. The share fades out with
    surface distance from the chin (JAW_REACH_*). Returns the number of vertices mostly on the jaw."""
    names = ["head", "snout", "jaw"] + [f"tongue.0{k}" for k in range(1, 5)]
    vg = {n: cage.vertex_groups.get(n) or cage.vertex_groups.new(name=n) for n in names}
    idx = {g.index: n for n, g in vg.items()}
    snout_y = rig.data.bones["snout"].head_local.y
    vs, tip = cage.data.vertices, rig.data.bones["jaw"].tail_local
    nose = min((v for v in vs if abs(v.co.x) < 3), key=lambda v: v.co.y).index
    chin = min((v for v in vs if abs(v.co.x) < 3 and v.co.y < tip.y + 15), key=lambda v: v.co.z).index
    d_up, d_lo = RIG.surface_distance(cage.data, [nose]), RIG.surface_distance(cage.data, [chin])
    reach = (rig.data.bones["jaw"].head_local - tip).length + JAW_REACH_EXTRA_MM
    moved = 0
    for v in vs:
        if v.co.y > hinge.y + THROAT_MM:
            continue
        share = min(1.0, max(0.0, (d_up[v.index] - d_lo[v.index]) / SURFACE_BLEND_MM + 0.5))
        share *= min(1.0, max(0.0, (reach - d_lo[v.index]) / JAW_REACH_FADE_MM))   # the jaw's pull dies out along the skin
        total = sum(g.weight for g in v.groups)
        if total <= 0 or share <= 0:
            continue
        w = {idx[g.group]: g.weight for g in v.groups if g.group in idx}
        if sum(w.values()) < 0.5 * total:           # neck, throat, chest: keep their bones, add the jaw's share
            for g in v.groups:
                g.weight *= 1 - share
            vg["jaw"].add([v.index], total * share, "ADD")
        else:                                       # the head: re-split between jaw and head/snout only
            for g in [g.group for g in v.groups if g.group not in idx]:
                cage.vertex_groups[g].remove([v.index])
            hs = w.get("head", 0.0) + w.get("snout", 0.0)
            head_f = w.get("head", 0.0) / hs if hs > 0 else float(v.co.y >= snout_y)
            new = {"jaw": total * share, "head": total * (1 - share) * head_f, "snout": total * (1 - share) * (1 - head_f)}
            for n in names:
                if new.get(n, 0.0) > 0:
                    vg[n].add([v.index], new[n], "REPLACE")
                elif n in w:
                    vg[n].remove([v.index])
        moved += share > 0.5
    return moved


def add_object(name, verts, faces, cage, rig, groups):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)     # mirrored teeth came out inside-out (red in the viewport)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    for coll in cage.users_collection:
        coll.objects.link(ob)
    for g, ids_w in groups.items():
        vg = ob.vertex_groups.new(name=g)
        for i, w in ids_w:
            vg.add([i], w, "REPLACE")
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    ob.modifiers.new("Subdivision", "SUBSURF").levels = 1
    ob.parent = rig
    return ob


def main():
    breed, out = sys.argv[sys.argv.index("--") + 1:][:2]
    cage, rig = bpy.data.objects[f"{breed}_cage"], bpy.data.objects[f"{breed}_rig"]
    bones = rig.data.bones
    # .copy(): edit mode (the tongue bones) rebuilds the bones and a bare head_local then reads freed memory
    hinge, tip = bones["jaw"].head_local.copy(), bones["jaw"].tail_local.copy()
    z_line = lambda y: hinge.z + (y - hinge.y) / (tip.y - hinge.y) * (tip.z - hinge.z)
    cav = Cavity(cage, tip.y - 30, hinge.y + 10, z_line)
    hw = cav.half_width()
    assert len(hw) > 5, f"no mouth cavity found along the jaw bone ({len(cav.cells)} cells)"
    # teeth and tongue start at the lower jaw's front: in front of it the slot is only the upper lip's overhang, and lower
    # incisors put there hung in the air below the chin once the mouth opened
    jaw_verts = split_jaw(cage, rig, hinge)
    jaw_g = cage.vertex_groups["jaw"].index
    jaw_front = min(v.co.y for v in cage.data.vertices if any(g.group == jaw_g and g.weight > 0.5 for g in v.groups))
    hw = {y: w for y, w in hw.items() if y >= jaw_front + JAW_FRONT_INSET_MM}

    rows = {}
    for name, inset, table, upper in (("upper", UPPER_INSET_MM, UPPER, True), ("lower", LOWER_INSET_MM, LOWER, False)):
        pts, s = arch(hw, inset)
        rows[name] = build_row(cav, hw, pts, s, table, upper)
    snout_y = bones["snout"].head_local.y          # a float: safe across edit mode
    up_v, up_f, up_short = rows["upper"]
    add_object(f"{breed}_teeth.upper", up_v, up_f, cage, rig,
               {"snout": [(i, 1.0) for i, v in enumerate(up_v) if v.y < snout_y],
                "head": [(i, 1.0) for i, v in enumerate(up_v) if v.y >= snout_y]})
    lo_v, lo_f, lo_short = rows["lower"]
    add_object(f"{breed}_teeth.lower", lo_v, lo_f, cage, rig, {"jaw": [(i, 1.0) for i in range(len(lo_v))]})

    tv, tf, rings = build_tongue(cav, hw)
    root, front = Vector((0, rings[-1], 0)), Vector((0, rings[0], 0))
    z_at = lambda y: sum(v.z for v in tv if abs(v.y - y) < 1e-3) / 8
    names = [f"tongue.0{k}" for k in range(1, 5)]
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for k, nm in enumerate(names):                 # tongue.01 at the root, tongue.04 at the tip
        y0 = root.y + (front.y - root.y) * k / 4
        y1 = root.y + (front.y - root.y) * (k + 1) / 4
        near = lambda y: min(rings, key=lambda r: abs(r - y))
        eb = rig.data.edit_bones[nm]
        eb.head, eb.tail = (0, y0, z_at(near(y0))), (0, y1, z_at(near(y1)))
        eb.roll = 0.0
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {nm: [] for nm in names}
    for i, v in enumerate(tv):                     # linear blend between neighbouring bone centres along the tongue
        u = (v.y - root.y) / (front.y - root.y) * 4 - 0.5
        a = min(max(int(math.floor(u)), 0), 3)
        f = min(max(u - a, 0.0), 1.0) if a < 3 else 0.0
        groups[names[a]].append((i, 1 - f))
        if f > 0:
            groups[names[a + 1]].append((i, f))
    add_object(f"{breed}_tongue", tv, tf, cage, rig, groups)

    report = {"breed": breed, "out": out, "cavity_cells": len(cav.cells), "depth_mm": [round(min(hw), 1), round(max(hw), 1)],
              "max_half_width_mm": round(max(hw.values()), 1), "teeth": [len(up_v) // 12, len(lo_v) // 12],
              "teeth_shortened_steps": [up_short, lo_short], "tongue_rings": len(rings), "jaw_verts": jaw_verts}
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("MOUTH_PARTS " + json.dumps(report))


if __name__ == "__main__":
    main()

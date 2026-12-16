"""Build the inside of a closed slit mouth: a lining under the lips, joined to the slit and closed into a pocket.

The owner cuts the mouth as a closed slit along the lip line (Dachshund 2026-12-16), not an open gap, so the ring-growing
of mouth_from_cut tangles on it. Here the skin within RINGS face rings of the slit is copied inward along its normals as
the lining, each slit edge is joined to its lining copy by one quad, and the lining's outer edge is closed by bridging its
upper half to its lower half. Everything below the mouth line in front of the jaw hinge then moves to the jaw bone
(weight_jaw). New vertices take the bone weights of the skin vertex they were copied from.

  blender -b --factory-startup <eyes.blend> --python blender/mouth_pocket.py -- <out.blend>
Prints one JSON line with the new self-crossings (must be 0).

Traps, both met on the Dachshund:
  - Thin jaw: the lower jaw is only 4-5 mm under the lip, so a fixed depth pokes through the chin. Each copy goes at most
    ROOM_SHARE of the way to the far skin (a ray along the inward normal).
  - Overlapping lips: at the sides the upper lip hangs ~2.5 mm outside and below the lower lip's edge, so the slit is a
    sideways overlap, not a gap, and "straight in" from the upper edge runs into the lower lip (25 crossings). The upper
    lip's edge goes in up between the lips instead (UP_LIFT): 0 crossings on the drawfit cage at 1.0; the head-warped
    candidate needs 2.0 (20 -> 2).
Debt: jaw-open test (jaw rotated about X, down): +22 crossings at 15 deg, +108 at 25 deg, and the mouth opens only a
sliver with a reversed-facing patch inside (seen 2026-12-17). 10 crossings remain on the Dachshund candidate (2 lining, 8 where the cap meets it), all inside the
closed mouth. The tongue is not built yet (its bones are fused to the head).
"""
import json
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

RINGS = 3            # face rings round the slit copied as the lining
DEPTH_MM = 2.5       # lining depth under the skin where there is room
ROOM_SHARE = 0.4     # at most this share of the way to the far skin
CAP_INSET = 0.85     # the cap's inner ring: this share of the way from the rim to its centre
BLEND_MM = 3.0       # the jaw's weight fades in over this much below the mouth line
UP_LIFT = 2.0        # upper-lip edge direction: level inward + this much up (1 = 45 degrees)


def crossings(bm, since):
    """Self-crossing triangle pairs that involve a vertex index >= since (the new geometry)."""
    bm.verts.index_update()
    co = [v.co.copy() for v in bm.verts]
    tris = [tuple(v.index for v in f.verts) for f in bm.faces]
    tri3 = [(t[0], t[i], t[i + 1]) for t in tris for i in range(1, len(t) - 1)]
    tree = BVHTree.FromPolygons(co, tri3)
    return sum(1 for a, b in tree.overlap(tree) if a < b and not set(tri3[a]) & set(tri3[b])
               and (max(tri3[a]) >= since or max(tri3[b]) >= since))


def weight_jaw(cage, rig, slit_pts, n_skin):
    """Move the head's share to `jaw` on everything below the mouth line in front of the jaw hinge: below the slit where
    the slit is (lower lip, chin, lower lining), and below the line from the mouth corner to the hinge behind it.
    Returns the number of vertices given jaw weight. Blend over BLEND_MM so the cheek does not tear at the line."""
    hinge = cage.matrix_world.inverted() @ rig.matrix_world @ rig.data.bones["jaw"].head_local
    pts = sorted(slit_pts, key=lambda c: c.y)                 # front (-y) to back
    corner = max(pts, key=lambda c: c.y)
    groups = {g.name: g for g in cage.vertex_groups}
    jaw = groups.get("jaw") or cage.vertex_groups.new(name="jaw")
    head_ids = [groups[n].index for n in ("head", "snout") if n in groups]
    moved = 0
    for v in cage.data.vertices:
        if v.co.y > hinge.y:
            continue
        if v.co.y <= corner.y:                                # under the slit: the lowest slit point near this y
            near = [c.z for c in pts if abs(c.y - v.co.y) < 6.0 and abs(c.x - v.co.x) < 12.0] or [min(c.z for c in pts)]
            line = min(near)
        else:                                                 # behind the corner: the corner-to-hinge line
            t = (v.co.y - corner.y) / max(hinge.y - corner.y, 1e-6)
            line = corner.z + t * (hinge.z - corner.z)
        share = min(1.0, max(0.0, (line - v.co.z) / BLEND_MM + 0.5))
        if share <= 0:
            continue
        head_w = sum(g.weight for g in v.groups if g.group in head_ids)
        if head_w <= 0:
            continue
        for g in v.groups:
            if g.group in head_ids:
                g.weight *= (1 - share)
        jaw.add([v.index], head_w * share, "ADD")
        moved += 1
    return moved


def ordered_loop(edges):
    adj = {}
    for e in edges:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    start = next(iter(adj))
    loop, prev = [start], None
    while True:
        nxt = [w for w in adj[loop[-1]] if w is not prev]
        if not nxt or nxt[0] is start:
            return loop
        prev = loop[-1]
        loop.append(nxt[0])


def main():
    out = sys.argv[sys.argv.index("--") + 1:][0]
    cage = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("_cage"))
    bm = bmesh.new()
    bm.from_mesh(cage.data)
    deform = bm.verts.layers.deform.verify()
    n_old = len(bm.verts)
    slit = [e for e in bm.edges if e.is_boundary]
    border = {v for e in slit for v in e.verts}
    band, front = set(), set(border)
    for _ in range(RINGS):
        ring = {f for v in front for f in v.link_faces} - band
        band |= ring
        front = {v for f in ring for v in f.verts}
    verts = {v for f in band for v in f.verts}
    nrm = {v: v.normal.copy() for v in verts}
    for v in border:                         # the upper lip's edge: in, up between the lips (see Traps)
        if sum(f.calc_center_median().z for f in v.link_faces) / len(v.link_faces) > v.co.z:
            flat = Vector((nrm[v].x, nrm[v].y, 0.0))
            if flat.length > 1e-6:
                nrm[v] = (flat.normalized() - Vector((0, 0, UP_LIFT))).normalized()
    skin = BVHTree.FromBMesh(bm)

    def depth(v):
        hit = skin.ray_cast(v.co - nrm[v] * 0.05, -nrm[v])
        return DEPTH_MM if hit[0] is None else min(DEPTH_MM, ROOM_SHARE * (hit[3] + 0.05))
    new = {}
    for v in verts:
        w = bm.verts.new(v.co - nrm[v] * depth(v))
        for g, wt in v[deform].items():      # follows the skin it was copied from
            w[deform][g] = wt
        new[v] = w
    for f in band:
        bm.faces.new([new[v] for v in reversed(f.verts)])
    for e in slit:                           # slit edge -> its lining copy
        loop = next(l for l in e.link_faces[0].loops if l.edge == e)
        a, b = loop.vert, loop.link_loop_next.vert
        bm.faces.new([b, a, new[a], new[b]])
    lining_crossings = crossings(bm, n_old)     # before the cap: tells a lining fault from a cap fault
    rim = ordered_loop([e for e in bm.edges if e.is_boundary])
    # the cap reaches in toward the rim's centre before it closes: a flat sheet from the upper rim to the lower one cut
    # through the lining behind the lips (95 crossings); a fan to the centre crossed nothing, so keep its shape in quads
    centre = sum((v.co for v in rim), Vector()) / len(rim)
    outer = []
    for v in rim:
        w = bm.verts.new(v.co.lerp(centre, CAP_INSET))
        for g, wt in v[deform].items():
            w[deform][g] = wt
        outer.append(w)
    for k in range(len(rim)):
        bm.faces.new([rim[k], rim[(k + 1) % len(rim)], outer[(k + 1) % len(rim)], outer[k]])
    i0 = max(range(len(outer)), key=lambda i: outer[i].co.x)          # the two mouth corners: widest each side
    outer = outer[i0:] + outer[:i0]
    i1 = min(range(len(outer)), key=lambda i: outer[i].co.x)
    upper, lower = outer[:i1 + 1], (outer[i1:] + outer[:1])[::-1]
    # bridge by arc-length share: a step that advances both halves makes a quad, one that advances one makes a tri
    # (pairing by index twisted the cap when the halves differ in count: 31 vs 43 gave 154 crossings)
    def shares(chain):
        d = [0.0]
        for p, q in zip(chain, chain[1:]):
            d.append(d[-1] + (q.co - p.co).length)
        return [x / d[-1] for x in d]
    su, sl = shares(upper), shares(lower)
    i = j = tris = 0
    while i < len(upper) - 1 or j < len(lower) - 1:
        nu = su[i + 1] if i < len(upper) - 1 else 2.0
        nl = sl[j + 1] if j < len(lower) - 1 else 2.0
        if abs(nu - nl) < 0.5 * min(su[i + 1] - su[i] if i < len(upper) - 1 else 1, sl[j + 1] - sl[j] if j < len(lower) - 1 else 1):
            face, i, j = [upper[i], upper[i + 1], lower[j + 1], lower[j]], i + 1, j + 1
        elif nu < nl:
            face, i = [upper[i], upper[i + 1], lower[j]], i + 1
        else:
            face, j = [upper[i], lower[j + 1], lower[j]], j + 1
        face = list(dict.fromkeys(face))
        if len(face) >= 3:
            try:
                bm.faces.new(face)
                tris += len(face) == 3
            except ValueError:
                pass
    bm.normal_update()
    new_crossings = crossings(bm, n_old)
    open_edges = sum(1 for e in bm.edges if e.is_boundary)
    slit_pts = [v.co.copy() for v in border]
    bm.to_mesh(cage.data)
    cage.data.update()
    rig = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
    jaw_verts = weight_jaw(cage, rig, slit_pts, n_old) if rig and "jaw" in rig.data.bones else 0
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("MOUTH_POCKET " + json.dumps({"out": out, "slit_edges": len(slit), "lining_verts": len(new),
                                        "cap_tris": tris, "jaw_verts": jaw_verts, "lining_crossings": lining_crossings, "open_edges": open_edges, "new_crossings": new_crossings,
                                        "upper": len(upper), "lower": len(lower)}))


if __name__ == "__main__":
    main()

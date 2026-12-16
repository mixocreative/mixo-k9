"""SIM MOUTH CUT - stands in for the owner's cut (research/mouth-part-contract.md, "The short path"). Blender side.

Job: open a copy of a retopo r3 dog and delete the skin faces of one band along the lip line, corner to corner, the way
the owner would select and delete them with X-mirror on. The border of the hole is then the lip line for
mouth_from_cut.py. The band is a test shape, not the owner's: per breed LENS says where it sits.
Run:  B <r3.blend> --python blender/sim_mouth_cut.py -- "<Breed>" --out <cut.blend> [--object <Breed>_r1]
      (--object: the cut-ready head, D-CUT-FIRST, where the cut comes before the eyes; default <Breed>_r2)
Traps:
  - The band is chosen symmetric in x, so the hole is exactly mirrored (the mesh is); `tidy` then makes it one simple disk.
  - The mesh keeps its Multires: deleting faces keeps the displacement of the faces left; that is what happens when the
    owner does it in Edit Mode too.
"""
import argparse
import os
import sys

import bmesh
import bpy
import numpy as np

sys.dont_write_bytecode = True

# per breed, how the stand-in hole is chosen:
#  "knots" (the lip band's middle as (y, z) points along the muzzle, nose toward -y), h (half height), xc (half width): the
#          faces whose centre lies in that band, facing the nose. The Labrador's lip band is a 2 x 3 patch on the muzzle's front.
#  "ring"  ((y, z) of a midline edge on the lip band), xc: the face ring (the row of quads through opposite edges) through
#          that edge, kept where |x| < xc. The French Bulldog's lip band is one row of faces round the muzzle; its front is
#          too dense to pick by a lens (a lens left a ragged 72-vertex border, which no ring can be grown from without folding).
LENS = {"French Bulldog": dict(ring=(-174.0, 224.0), xc=34.0),
        "Labrador": dict(knots=[(-530, 558.0), (-470, 558.0)], h=9.0, xc=38.0),
        # cut-ready Beagle (D-CUT-FIRST): the face row between the lip line (z 323.5) and the loop under it (319.6)
        "Beagle": dict(ring=(-279.7, 321.6), xc=28.0)}
NORMAL_Y = -0.15


def auto_ring(co, head, lip_z, corner_y):
    """The `ring` entry for a breed with no hand-picked one (D-DRYRUN-1): the cut-ready lip line is at `lip_z`, the loop under
    it 4 mm lower, so the Beagle's recipe is the face row at lip_z - 2 through the frontmost midline vertex there; it is
    kept to 0.6 of the muzzle's half width in front of the mouth corners (`corner_y`)."""
    mid = np.nonzero(head & (np.abs(co[:, 0]) < 1e-3) & (co[:, 1] < corner_y))[0]       # the muzzle's front midline (body excluded)
    v = mid[np.argmin(np.abs(co[mid, 2] - (lip_z - 2.0)))]   # the vertex nearest the lip line's height: a large dog's rows are 10+ mm apart
    y, lip_z = co[v, 1], co[v, 2] + 2.0
    xc = 0.6 * np.abs(co[head & (np.abs(co[:, 2] - co[v, 2]) < 3.0) & (co[:, 1] < corner_y), 0]).max()
    return dict(ring=(float(y), lip_z - 2.0), xc=float(xc))


def ring_faces(co, quads, piece, p):
    """Ids of the face ring through the midline edge nearest p["ring"] (y, z), kept where the face centre has |x| < p["xc"] and
    reached from the midline without leaving that range."""
    by_edge = {}
    for f, q in enumerate(quads):
        if piece[f] in (0, 1):
            for a, b in zip(q, np.roll(q, -1)):
                by_edge.setdefault(frozenset((int(a), int(b))), []).append(f)
    mid = [(e, fs) for e, fs in by_edge.items() if len(fs) == 2 and all(abs(co[v][0]) < 1e-3 for v in e)]
    edge, faces = min(mid, key=lambda m: np.linalg.norm(co[list(m[0])].mean(axis=0)[1:] - p["ring"]))
    centres = co[quads].mean(axis=1)

    def walk(f, e):
        out = []
        while abs(centres[f][0]) < p["xc"] and f not in out:
            out.append(f)
            qq = list(quads[f])
            es = [frozenset((int(a), int(b))) for a, b in zip(qq, np.roll(qq, -1))]
            e = es[(es.index(e) + 2) % 4]
            f = next(g for g in by_edge[e] if g != f)
        return out
    return np.array(sorted(set(walk(faces[0], edge)) | set(walk(faces[1], edge))))


def lens_faces(co, quads, piece, normals, p):
    """Indices of the head faces (piece 1) whose centre lies in the lip band p, facing the nose."""
    if "ring" in p:
        return ring_faces(co, quads, piece, p)
    c = co[quads].mean(axis=1)
    ys, zs = zip(*p["knots"])
    near = np.abs(c[:, 2] - np.interp(c[:, 1], ys, zs)) < p["h"]
    return np.nonzero(near & (np.abs(c[:, 0]) < p["xc"]) & (piece == 1) & (c[:, 1] < ys[-1]) & (c[:, 1] > ys[0]) & (normals[:, 1] < NORMAL_Y))[0]


def tidy(quads, sel, centres, mirror, skin):
    """`sel` (face ids) made one simple, mirrored disk: the biggest connected part, its mirror
    added, enclosed gaps filled (in `skin`, the face ids of the one closed skin), a vertex touching two separate fans given
    all its faces. Repeats until it settles; it grows the hole, never thins it. Why: a lens cut through dense faces leaves islands and pinch points,
    and the owner's hole is one clean border (mouth_from_cut refuses anything else)."""
    sel = {int(f) for f in sel}
    by_edge = {}
    for f, q in enumerate(quads):
        for a, b in zip(q, np.roll(q, -1)):
            by_edge.setdefault(frozenset((int(a), int(b))), []).append(f)
    adj = [{g for a, b in zip(q, np.roll(q, -1)) for g in by_edge[frozenset((int(a), int(b)))] if g != f} for f, q in enumerate(quads)]
    at_vertex = {}
    for f, q in enumerate(quads):
        for v in q:
            at_vertex.setdefault(int(v), set()).add(f)

    def parts(members, within=None):
        left, out = set(members), []
        while left:
            comp, todo = set(), [left.pop()]
            comp.add(todo[0])
            while todo:
                for g in adj[todo.pop()] & left & (within if within is not None else left):
                    left.discard(g)
                    comp.add(g)
                    todo.append(g)
            out.append(comp)
        return out

    seed = next(iter(max(parts(sel), key=len)))
    for _ in range(50):
        before = set(sel)
        sel |= {int(mirror[f]) for f in sel}
        sel = next(c for c in parts(sel) if seed in c)
        sel |= {f for c in sorted(parts(skin - sel), key=len)[:-1] for f in c}   # all but the big outside
        for v, around in at_vertex.items():
            mine = sel & around
            fans = parts(mine, within=around)
            if len(fans) > 1:
                sel |= around
        if sel == before:
            break
    return np.array(sorted(sel))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--object", default=None)
    ap.add_argument("--lip-z", type=float, default=None, help="cut-ready report muzzle.lip.lipZ; with --corner-y: auto ring")
    ap.add_argument("--corner-y", type=float, default=None, help="cut-ready report muzzle.lip.cornerY")
    args = ap.parse_args(argv)
    obj = bpy.data.objects[args.object or f"{args.name}_r2"]
    me = obj.data
    co = np.array([v.co[:] for v in me.vertices])
    quads = np.array([list(p.vertices) for p in me.polygons])
    normals = np.array([p.normal[:] for p in me.polygons])
    piece = np.array([d.value for d in me.attributes["k9_r1_piece"].data])
    lens = LENS[args.name] if args.name in LENS and not args.lip_z else auto_ring(co, np.isin(np.arange(len(co)), quads[piece == 1]), args.lip_z, args.corner_y)
    print("SIMCUT lens", lens)
    hit = lens_faces(co, quads, piece, normals, lens)
    centres = co[quads].mean(axis=1)
    mirror = np.argmin(np.linalg.norm(centres[:, None] * (-1, 1, 1) - centres[None], axis=2), axis=1) if len(quads) < 5000 else None
    hit = tidy(quads, hit, centres, mirror, set(np.nonzero(piece <= 1)[0].tolist()))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[int(i)] for i in hit], context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=args.out, compress=True)
    print(f"SIMCUT {args.name}: {len(hit)} faces deleted")


if __name__ == "__main__":
    main()

"""REMESH RAW DOG - spike (D-REMESH-1): rebuild a breed's raw Hunyuan3D dog as a low-poly all-quad cage, by QuadriFlow.

One job: raw mm mesh -> clean -> cut at x=0 -> QuadriFlow the half at 1500/3000/5000 faces for the whole dog -> Mirror (merge,
clip) -> fit under the live Mirror + Subdivision Surface -> measure -> contact sheet + .blend. Shared code is untouched.

Run (Blender 5.2, one job at a time):
  blender -b --python blender/remesh_raw_dog.py -- [--breed beagle] [--targets 1500,3000,5000]
Reads  .tmp/dogbuild/prep-mm.blend  object "<Breed>_target" (the Hunyuan raw, mm, true size, dog faces -Y, Z up).
Writes .tmp/dogbuild/remesh/<breed>_remesh.blend (built from the owner's startup.blend, dog in its own collection),
       <breed>_remesh_<N>.jpg sheets (<=1600 px wide) and <breed>_remesh.json (numbers).

Traps:
  - QuadriFlow only sees the half, so symmetry is by construction: the boundary verts are snapped to x=0 BEFORE the Mirror
    modifier merges them, otherwise the seam keeps a crack or a 0.1 mm step.
  - The fit moves cage verts along the normal of the SUBDIVIDED surface, under the live Mirror, so Subsurf shrink is
    compensated and symmetry cannot break (the mirrored half is a reflection, never fitted on its own).
  - The reference for the fit is the cleaned half plus its own reflection; the numbers are measured against the ORIGINAL raw.
"""
import bpy, bmesh, os, sys, json, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, ".tmp", "dogbuild", "remesh")
PREP = os.path.join(ROOT, ".tmp", "dogbuild", "prep-mm.blend")
STARTUP = os.path.join(bpy.utils.user_resource("CONFIG"), "startup.blend")
VOXEL_MM = 2.0          # cleaning voxel: thin enough for ears/tail, coarse enough to close pinholes
FIT_ROUNDS, FIT_DAMP = 10, 0.8


def bvh_of(obj_or_pairs):
    """BVH from (verts, tris) pairs of world-space points; used for nearest-surface queries."""
    verts, tris = obj_or_pairs
    return BVHTree.FromPolygons(verts, tris)


def mesh_world(obj, depsgraph=None):
    """World-space (verts, tris) of an object, evaluated when a depsgraph is given. Side effect: none."""
    ob = obj.evaluated_get(depsgraph) if depsgraph else obj
    me = ob.to_mesh()
    me.calc_loop_triangles()
    v = [obj.matrix_world @ p.co for p in me.vertices]
    t = [tuple(lt.vertices) for lt in me.loop_triangles]
    ob.to_mesh_clear()
    return v, t


def centre_tail(raw, y0=255.0, ramp=30.0, bin_mm=15.0, z0=300.0):
    """Pulls the tail's sideways lean back onto x=0 (the dog faces -Y, rump at +Y). Returns the largest shift in mm.

    Trap: the Hunyuan tail curves ~30 mm to one side while the body is symmetric to 0.1 mm; cutting at x=0 and
    mirroring then grows a second tail. Per height bin the verts above z0 and behind y0 move by the bin's mean x, faded in over `ramp` mm.
    shortcut: a lean-only fix (no twist), fine for a saber tail; a curled tail needs its own treatment."""
    bins = {}
    for v in raw.data.vertices:
        if v.co.y > y0 and v.co.z > z0:      # z0: keep the hind legs out of it
            bins.setdefault(int(v.co.z // bin_mm), []).append(v.co.x)
    centre = {k: sum(xs) / len(xs) for k, xs in bins.items()}
    worst = 0.0
    for v in raw.data.vertices:
        if v.co.y > y0 and v.co.z > z0:
            w = min(1.0, (v.co.y - y0) / ramp)
            d = w * centre[int(v.co.z // bin_mm)]
            v.co.x -= d; worst = max(worst, abs(d))
    raw.data.update()
    return round(worst, 1)


def clean_raw(raw, voxel=VOXEL_MM):
    """Largest shell only, holes filled, voxel-remeshed so it is manifold. Returns a new object (the raw is untouched)."""
    ob = raw.copy(); ob.data = raw.data.copy(); ob.name = raw.name + "_clean"
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    seen, shells = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, shell = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop(); shell.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index); stack.append(h)
        shells.append(shell)
    keep = set(max(shells, key=len))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bm.to_mesh(ob.data); bm.free()
    ob.data.remesh_voxel_size = voxel
    ob.data.remesh_voxel_adaptivity = 0.0
    select_only(ob)
    bpy.ops.object.voxel_remesh()
    return ob


def select_only(ob):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def cut_half(ob, keep_positive=True):
    """Bisect at x=0 and drop the other side. The cut edge becomes the boundary QuadriFlow preserves."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(1, 0, 0),
                           clear_inner=keep_positive, clear_outer=not keep_positive)
    for v in bm.verts:
        if abs(v.co.x) < 1e-4:
            v.co.x = 0.0
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(ob.data); bm.free()


def symmetric_reference(half):
    """BVH of the cut half plus its reflection: a symmetric stand-in for the raw, for the fit."""
    v, t = mesh_world(half)
    n = len(v)
    v2 = v + [Vector((-p.x, p.y, p.z)) for p in v]
    t2 = t + [(a + n, b + n, c + n) for a, b, c in t]
    return BVHTree.FromPolygons(v2, t2)


def quadriflow(half, faces_whole, name):
    """QuadriFlow a copy of the half to faces_whole/2 faces; boundary and sharp preserved; boundary snapped to x=0."""
    ob = half.copy(); ob.data = half.data.copy(); ob.name = name
    bpy.context.scene.collection.objects.link(ob)
    select_only(ob)
    r = bpy.ops.object.quadriflow_remesh(use_mesh_symmetry=False, use_preserve_sharp=True, use_preserve_boundary=True,
                                         preserve_attributes=False, smooth_normals=False, mode='FACES',
                                         target_faces=int(faces_whole * 0.58), seed=0)
    assert r == {'FINISHED'}, r
    # Every boundary vert IS the seam (the half is otherwise closed). QuadriFlow lets them drift up to ~3 mm on thin parts
    # (tail), which Mirror's merge then cannot close: snap them all, not only the ones already near x=0.
    cnt = {}
    for p in ob.data.polygons:
        for k in p.edge_keys:
            cnt[k] = cnt.get(k, 0) + 1
    for k, c in cnt.items():
        if c == 1:
            for i in k:
                ob.data.vertices[i].co.x = 0.0
    return ob


def add_mirror_subsurf(ob, level=2):
    m = ob.modifiers.new("Mirror", 'MIRROR')
    m.use_axis[0] = True; m.use_clip = True; m.use_mirror_merge = True; m.merge_threshold = 0.05
    s = ob.modifiers.new("Subdivision", 'SUBSURF')
    s.levels = level; s.render_levels = level; s.boundary_smooth = 'ALL'
    return m, s


def fit_half(ob, ref_bvh, n_half):
    """Move the half cage's verts along the subdivided-surface normal to the symmetric reference. Mirror stays live."""
    for _ in range(FIT_ROUNDS):
        dg = bpy.context.evaluated_depsgraph_get()
        eo = ob.evaluated_get(dg); me = eo.to_mesh()   # modifier order keeps the first n_half verts = the half cage
        moves = []
        for i in range(n_half):
            p = me.vertices[i].co.copy(); nrm = me.vertices[i].normal.copy()
            hit = ref_bvh.find_nearest(p)
            if hit[0] is None:
                moves.append(Vector()); continue
            d = (hit[0] - p).dot(nrm) * nrm
            moves.append(d * FIT_DAMP)
        eo.to_mesh_clear()
        for i, d in enumerate(moves):
            v = ob.data.vertices[i]
            v.co += d
            if v.co.x < 0.3:        # seam and its clip: stay on or inside the plane
                v.co.x = 0.0 if abs(v.co.x) < 1.0 else v.co.x
        ob.data.update()


def apply_mirror(ob):
    """Applies only the Mirror modifier (Subsurf stays live as the look)."""
    select_only(ob)
    bpy.ops.object.modifier_apply(modifier="Mirror")


def cage_stats(ob):
    me = ob.data
    quads = sum(1 for p in me.polygons if len(p.vertices) == 4)
    cnt = {}
    for p in me.polygons:
        for k in p.edge_keys:
            cnt[k] = cnt.get(k, 0) + 1
    open_e = sum(1 for k in me.edges if cnt.get(tuple(sorted(k.vertices)), 0) != 2)
    kd = KDTree(len(me.vertices))
    for i, v in enumerate(me.vertices):
        kd.insert(v.co, i)
    kd.balance()
    sym = max(kd.find(Vector((-v.co.x, v.co.y, v.co.z)))[2] for v in me.vertices)
    bad = [me.vertices[i].co for k in me.edges if cnt.get(tuple(sorted(k.vertices)), 0) != 2 for i in k.vertices]
    where = [[round(min(c), 1), round(max(c), 1)] for c in zip(*bad)] if bad else None
    return dict(openAt=where, faces=len(me.polygons), quadsPct=round(100 * quads / len(me.polygons), 2), openEdges=open_e,
                symmetryMm=round(sym, 5), verts=len(me.vertices))


def dist_stats(pts, bvh):
    d = sorted(bvh.find_nearest(p)[3] for p in pts)
    return [round(sum(d) / len(d), 3), round(d[int(0.95 * (len(d) - 1))], 3), round(d[-1], 3)]


def sub_vs_raw(ob, raw_bvh, raw_pts):
    """[mean, p95, max] mm of the evaluated Subsurf-2 surface to the raw, and raw to it."""
    dg = bpy.context.evaluated_depsgraph_get()
    v, t = mesh_world(ob, dg)
    return dict(cageToRaw=dist_stats(v, raw_bvh), rawToCage=dist_stats(raw_pts, BVHTree.FromPolygons(v, t)),
                subVerts=len(v))


# ---------------------------------------------------------------- sheet
VIEWS = [("front", (0, -1, 0), (0, 0, 255), 620, "front.png"),
         ("three-quarter head", (0.6, -0.75, 0.2), (0, -230, 370), 380, "head-34.png"),
         ("side", (1, 0, 0), (0, 0, 255), 800, "side.png")]
TILE = 400


def render_tile(objs, view, path, wire):
    """Workbench render of the given objects only (everything else hidden for the shot, restored after)."""
    from mathutils import Vector as V
    sc = bpy.context.scene
    name, d, look, scale, _ = view
    cam_data = bpy.data.cameras.new("tmpcam"); cam_data.type = 'ORTHO'; cam_data.ortho_scale = scale; cam_data.clip_end = 1e5
    cam = bpy.data.objects.new("tmpcam", cam_data); sc.collection.objects.link(cam)
    base = objs[0].location
    target = V(look) + base
    dirv = V(d).normalized()
    cam.location = target + dirv * 3000
    cam.rotation_euler = (-dirv).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    hid = {o: o.hide_render for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_render = o not in objs
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x = sc.render.resolution_y = TILE
    sc.render.resolution_percentage = 100
    sc.render.filepath = path
    sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'SINGLE'
    sc.display.shading.single_color = (0.78, 0.76, 0.72)
    sc.display.shading.show_cavity = False
    w = sc.world
    old = tuple(w.color) if w else None
    if w:
        w.use_nodes = False; w.color = (0.96, 0.96, 0.96)
    bpy.ops.render.render(write_still=True)
    if w:
        w.color = old
    for o, h in hid.items():
        o.hide_render = h
    sc.collection.objects.unlink(cam); bpy.data.objects.remove(cam); bpy.data.cameras.remove(cam_data)


def make_sheet(breed, n, raw, cage, wire_ob, photos_dir, out):
    from PIL import Image, ImageDraw
    tmp = os.path.join(OUT, "_tiles"); os.makedirs(tmp, exist_ok=True)
    cols = ["photo", "raw (Hunyuan)", f"cage wire ({n})", f"cage + Subsurf 2"]
    sheet = Image.new("RGB", (TILE * 4, (TILE + 18) * 3 + 20), "white")
    dr = ImageDraw.Draw(sheet)
    for c, t in enumerate(cols):
        dr.text((c * TILE + 6, 4), t, fill="black")
    for r, view in enumerate(VIEWS):
        y = 20 + r * (TILE + 18)
        dr.text((6, y), view[0], fill="black")
        ph = Image.open(os.path.join(photos_dir, view[4])).convert("RGB")
        ph.thumbnail((TILE, TILE)); bg = Image.new("RGB", (TILE, TILE), "white")
        bg.paste(ph, ((TILE - ph.width) // 2, (TILE - ph.height) // 2)); sheet.paste(bg, (0, y + 14))
        for c, objs in enumerate(([raw], [wire_ob, cage], [cage])):
            if c == 1:
                cage.modifiers["Subdivision"].show_render = False      # wire column shows the CAGE, not the subdivided look
            p = os.path.join(tmp, f"{n}_{r}_{c}.png")
            render_tile(objs, view, p, wire=(c == 1))
            if c == 1:
                cage.modifiers["Subdivision"].show_render = True
            sheet.paste(Image.open(p).convert("RGB"), ((c + 1) * TILE, y + 14))
    sheet.thumbnail((1600, 4000))
    sheet.save(out, quality=88)


def main(argv):
    breed, targets = "beagle", [1500, 3000, 5000]
    if "--breed" in argv: breed = argv[argv.index("--breed") + 1]
    if "--targets" in argv: targets = [int(x) for x in argv[argv.index("--targets") + 1].split(",")]
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_homefile(filepath=STARTUP, load_ui=True)       # owner's startup: mm, clip, lights, stage kept
    sc = bpy.context.scene
    coll = bpy.data.collections.new(f"{breed.title()}_remesh"); sc.collection.children.link(coll)
    nm = breed.replace("-", " ").title() + "_target"
    with bpy.data.libraries.load(PREP) as (src, dst):
        dst.objects = [nm]
    raw = dst.objects[0]; raw.name = f"{breed.title()}_raw"; sc.collection.objects.link(raw)
    tail_shift = centre_tail(raw)
    raw_v, raw_t = mesh_world(raw)
    raw_bvh = BVHTree.FromPolygons(raw_v, raw_t)
    clean = clean_raw(raw)
    cl_v, cl_t = mesh_world(clean)
    report = dict(breed=breed, tailCentredMm=tail_shift, raw=dict(verts=len(raw_v), tris=len(raw_t), bboxMm=[[round(min(c), 1), round(max(c), 1)] for c in zip(*raw_v)]),
                  cleanVsRaw=dist_stats(cl_v, raw_bvh), cleanOpenEdges=cage_stats(clean)["openEdges"], cleanFaces=len(clean.data.polygons), targets={})
    half = clean; cut_half(half)
    ref = symmetric_reference(half)
    photos = os.path.join(ROOT, "blender", "reference", "images", breed)
    for k, n in enumerate(targets):
        ob = quadriflow(half, n, f"{breed.title()}_cage_{n}")
        n_half = len(ob.data.vertices)
        add_mirror_subsurf(ob)
        fit_half(ob, ref, n_half)
        apply_mirror(ob)
        st = cage_stats(ob)
        st.update(sub_vs_raw(ob, raw_bvh, raw_v)); report["targets"][n] = st
        wire = ob.copy(); wire.data = ob.data; wire.name = ob.name + "_wire"; wire.modifiers.clear()
        wire.display_type = 'WIRE'; sc.collection.objects.link(wire)
        ob.location.x = 800 * (k + 1); wire.location.x = ob.location.x
        for o in (ob, wire):
            sc.collection.objects.unlink(o); coll.objects.link(o)
        wire.hide_render = False
        ob.hide_set(False)
        make_sheet(breed, n, raw, ob, wire, photos, os.path.join(OUT, f"{breed}_remesh_{n}.jpg"))
        print(json.dumps({"k9": "remesh", "target": n, **st}), flush=True)
    sc.collection.objects.unlink(raw); coll.objects.link(raw); raw.location.x = -800
    bpy.data.objects.remove(clean)            # the 160k-face working copy is not a deliverable; the raw stays as reference
    with open(os.path.join(OUT, f"{breed}_remesh.json"), "w") as f:
        json.dump(report, f, indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{breed}_remesh.blend"))
    print(json.dumps({"k9": "remesh-done", **report}), flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

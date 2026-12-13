"""Clean a raw Hunyuan3D dog mesh into the k9 reference frame (Blender 5.2, headless).

Job: raw glb -> oriented, scaled, hole-filled, largest-shell mesh + renders. One mesh in, one mesh out.
Run:  blender -b --factory-startup --python clean_reference.py -- RAW.glb OUT.glb WITHERS_M RENDER_PREFIX \
        [--rot RX,RY,RZ] [--flip] [--raw-prefix P] [--max-tris 300000] [--wx 0.30,0.42]
Frame out: nose toward -Y, Z up, paws at Z=0, centred on X/Y, withers at WITHERS_M.
Traps:
 * Orientation of Hunyuan output varies by image, so --rot (degrees, applied first) and --flip (180 about Z) are
   chosen by LOOKING at the raw render; the script never guesses which end is the nose.
 * Withers are NOT the highest point (the head may be higher). They are measured as the highest vertex in the
   --wx window (fractions of total length measured from the nose): default 30-42 %, the shoulder/back region.
 * Raw renders use the same transform + cameras as clean renders but no cleanup, so they show the raw defects.
Prints one JSON line (RESULT {...}) with the stats the caller records.
"""
import bpy, bmesh, sys, json, math, os
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
pos = [a for a in argv if not a.startswith("--")]
raw, out, withers, prefix = pos[0], pos[1], float(pos[2]), pos[3]
def opt(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
rot = [math.radians(float(v)) for v in opt("--rot", "0,0,0").split(",")]
flip = "--flip" in argv
raw_prefix = opt("--raw-prefix")
max_tris = int(opt("--max-tris", 300000))
wx0, wx1 = [float(v) for v in opt("--wx", "0.30,0.42").split(",")]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=raw)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
if len(objs) > 1: bpy.ops.object.join()
ob = bpy.context.active_object
ob.name = "dog"
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = ob.data

def world_pts():
    return [v.co for v in me.vertices]

def orient():
    """Rotate by --rot / --flip, drop paws to Z=0, centre XY, scale so the withers hit WITHERS_M."""
    m = Euler(rot, "XYZ").to_matrix().to_4x4()
    if flip: m = Euler((0, 0, math.pi)).to_matrix().to_4x4() @ m
    me.transform(m)
    mn = Vector((min(v.co.x for v in me.vertices), min(v.co.y for v in me.vertices), min(v.co.z for v in me.vertices)))
    mx = Vector((max(v.co.x for v in me.vertices), max(v.co.y for v in me.vertices), max(v.co.z for v in me.vertices)))
    me.transform(__import__("mathutils").Matrix.Translation(Vector((-(mn.x + mx.x) / 2, -(mn.y + mx.y) / 2, -mn.z))))
    mn.y, mx.y = -(mx.y - mn.y) / 2, (mx.y - mn.y) / 2
    L = mx.y - mn.y
    # nose is at -Y: window measured from the nose end
    lo, hi = mn.y + wx0 * L, mn.y + wx1 * L
    wz = max(v.co.z for v in me.vertices if lo <= v.co.y <= hi)
    s = withers / wz
    me.transform(__import__("mathutils").Matrix.Scale(s, 4))
    return s, wz

s, wz = orient()
me.update()

# ---------- renders ----------
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.resolution_x, sc.render.resolution_y = 900, 700
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "SINGLE"
sc.display.shading.single_color = (0.78, 0.7, 0.55)
sc.display.shading.show_cavity = True
sc.render.film_transparent = False
w = bpy.data.worlds.new("w"); w.color = (0.85, 0.85, 0.85); sc.world = w
cam_d = bpy.data.cameras.new("c"); cam_d.type = "ORTHO"
cam = bpy.data.objects.new("c", cam_d); sc.collection.objects.link(cam); sc.camera = cam

def dims():
    xs = [v.co for v in me.vertices]
    return (max(v.x for v in xs) - min(v.x for v in xs), max(v.y for v in xs) - min(v.y for v in xs), max(v.z for v in xs))

def look(loc, target, scale):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    # straight-down view: track-quat is degenerate there, so use a fixed rotation with nose up in the image
    cam.rotation_euler = (0, 0, 0) if abs(d.x) < 1e-6 and abs(d.y) < 1e-6 else d.to_track_quat("-Z", "Y").to_euler()
    cam_d.ortho_scale = scale

def render_all(p):
    dx, dy, dz = dims(); c = (0, 0, dz / 2); big = max(dy, dz * 900 / 700) * 1.15  # ortho_scale spans the WIDE side (900 px), so tall dogs need dz scaled up or the paws crop
    # also draw the withers line as a thin plane-free check: report in filename only
    shots = {"side": ((dy * 3, 0, c[2]), c, big), "front": ((0, -dy * 3, c[2]), c, big),
             "back": ((0, dy * 3, c[2]), c, big), "top": ((0, 0, dz * 4), (0, 0, 0), dy * 1.15 * 900 / 700),
             "three_quarter": ((dy * 2.2, -dy * 2.2, dz * 1.1), c, big),
             "head": ((dy * 1.5, -dy * 1.2, dz * 0.95), (0, -dy * 0.38, dz * 0.8), dz * 0.7)}
    for name, (loc, tgt, sz) in shots.items():
        look(loc, tgt, sz); sc.render.filepath = f"{p}_{name}.png"; bpy.ops.render.render(write_still=True)

if raw_prefix: render_all(raw_prefix)

# ---------- cleanup: largest shell, fill holes ----------
bm = bmesh.new(); bm.from_mesh(me)
bm.verts.ensure_lookup_table()
seen, shells = set(), []
for f in bm.faces:
    if f.index in seen: continue
    stack, comp = [f], []; seen.add(f.index)
    while stack:
        g = stack.pop(); comp.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen: seen.add(h.index); stack.append(h)
    shells.append(comp)
shells.sort(key=len, reverse=True)
dropped = sum(len(c) for c in shells[1:])
bmesh.ops.delete(bm, geom=[f for c in shells[1:] for f in c], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
holes_before = sum(1 for e in bm.edges if e.is_boundary)
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me); bm.free(); me.update()

if len(me.polygons) > max_tris:
    mod = ob.modifiers.new("d", "DECIMATE"); mod.ratio = max_tris / len(me.polygons)
    bpy.ops.object.modifier_apply(modifier="d")
bpy.ops.object.shade_smooth()

bm = bmesh.new(); bm.from_mesh(me)
nonman = sum(1 for e in bm.edges if not e.is_manifold)
bnd = sum(1 for e in bm.edges if e.is_boundary)
vol = bm.calc_volume(signed=True)
bm.free()
dx, dy, dz = dims()
render_all(prefix)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=False, export_apply=True)
print("RESULT " + json.dumps({"tris": len(me.polygons), "verts": len(me.vertices), "shells_dropped_faces": dropped,
      "boundary_edges_before_fill": holes_before, "boundary_edges": bnd, "nonmanifold_edges": nonman, "watertight": nonman == 0,
      "volume_m3": round(vol, 5), "size_xyz_m": [round(dx, 3), round(dy, 3), round(dz, 3)], "scale": s, "withers_raw": wz,
      "highest_point_y_sign(neg=nose_at_-Y)": round(max(me.vertices, key=lambda v: v.co.z).co.y, 3)}))

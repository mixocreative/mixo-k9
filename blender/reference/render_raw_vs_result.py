"""The picture gate: raw reference | exported dog, the same camera and the same grey, per breed.

Job: pictures a person reads to say whether an exported dog is still the dog its reference shows
(ears, face, muzzle, chest, tail). Numbers cannot say that. Two steps, one file:
  1. Blender renders the tiles (Workbench, orthographic, as clean_reference.py):
       blender -b --factory-startup --python render_raw_vs_result.py -- TILES_DIR [breed-id ...] [--k9-out DIR]
     For each breed (default: every <id>_hunyuan.glb here that has DIR/<id>/detail.glb; DIR defaults to
     ../placeholder/k9_out) it writes TILES_DIR/<id>_{raw,result}_{three_quarter,head}.png.
  2. Plain Python (needs Pillow) joins them:
       python render_raw_vs_result.py --sheet TILES_DIR OUT.jpg [--rows 4]
     OUT.jpg is the whole sheet, one row per breed: raw | result (three-quarter), raw | result (head).
     With --rows N it also writes OUT-1.jpg, OUT-2.jpg ... of N breeds each, big enough to read.
Trap: the camera is set from the RAW mesh's size and used for both, so a result that grew, shrank
or moved shows it. Do not fit the camera to each mesh.
Trap: the result is the exported detail.glb, not the surface in dogs.blend: what the app will load.
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = ("three_quarter", "head")


def sheet(tiles, out, rows):
    from PIL import Image, ImageDraw
    ids = sorted({os.path.basename(p).split("_raw_")[0] for p in glob.glob(os.path.join(tiles, "*_raw_head.png"))})
    w, h, label = 450, 350, 16

    def row(breed):
        strip = Image.new("RGB", (w * 4, h + label), "white")
        for i, name in enumerate(f"{breed}_{kind}_{view}.png" for view in VIEWS for kind in ("raw", "result")):
            strip.paste(Image.open(os.path.join(tiles, name)).convert("RGB").resize((w, h)), (i * w, label))
        ImageDraw.Draw(strip).text((4, 2), f"{breed}:  raw reference | exported dog (three-quarter)      raw reference | exported dog (head)", fill="black")
        return strip

    def join(strips, path):
        page = Image.new("RGB", (w * 4, (h + label) * len(strips)), "white")
        for i, strip in enumerate(strips):
            page.paste(strip, (0, i * (h + label)))
        page.save(path, quality=88)

    strips = [row(breed) for breed in ids]
    join(strips, out)
    for n in range(0, len(strips), rows or len(strips)):
        if rows:
            join(strips[n:n + rows], f"{os.path.splitext(out)[0]}-{n // rows + 1}.jpg")
    print(f"{len(ids)} breeds -> {out}")


def render(tiles, ids, k9_out):
    import bpy
    from mathutils import Vector
    os.makedirs(tiles, exist_ok=True)
    for breed in ids:
        shots = None
        for kind, path in (("raw", os.path.join(HERE, f"{breed}_hunyuan.glb")), ("result", os.path.join(k9_out, breed, "detail.glb"))):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=path)
            scene = bpy.context.scene
            # Trap: for a skinned .glb the importer also adds an "Icosphere" mesh as its bone shape.
            for obj in [o for o in scene.objects if o.type != "MESH" or o.name.startswith("Icosphere")]:
                obj.hide_render = True
            meshes = [o for o in scene.objects if not o.hide_render]
            for obj in meshes:
                for poly in obj.data.polygons:
                    poly.use_smooth = True
            scene.render.engine = "BLENDER_WORKBENCH"
            scene.render.resolution_x, scene.render.resolution_y = 900, 700
            shading = scene.display.shading
            shading.light, shading.color_type, shading.single_color, shading.show_cavity = "STUDIO", "SINGLE", (0.62, 0.6, 0.57), True
            scene.world = bpy.data.worlds.new("w")
            scene.world.color = (0.75, 0.75, 0.75)
            data = bpy.data.cameras.new("c")
            data.type = "ORTHO"
            cam = bpy.data.objects.new("c", data)
            scene.collection.objects.link(cam)
            scene.camera = cam
            if shots is None:                                 # from the raw mesh; the result is seen through the same camera
                bpy.context.view_layer.update()
                pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
                dy, dz = max(p.y for p in pts) - min(p.y for p in pts), max(p.z for p in pts)
                mid_y = (max(p.y for p in pts) + min(p.y for p in pts)) / 2
                centre = (0, mid_y, dz / 2)
                shots = {"three_quarter": ((dy * 2.2, mid_y - dy * 2.2, dz * 1.1), centre, max(dy, dz * 900 / 700) * 1.15),
                         "head": ((dy * 1.5, mid_y - dy * 1.2, dz * 0.95), (0, mid_y - dy * 0.38, dz * 0.8), dz * 0.7)}
            for view in VIEWS:
                at, target, scale = shots[view]
                cam.location = at
                cam.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
                data.ortho_scale = scale
                scene.render.filepath = os.path.join(tiles, f"{breed}_{kind}_{view}.png")
                bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    value = lambda flag: args[args.index(flag) + 1] if flag in args else None
    if "--sheet" in args:
        at = args.index("--sheet")
        sheet(args[at + 1], args[at + 2], int(value("--rows") or 0))
    else:
        k9_out = value("--k9-out") or os.path.join(HERE, "..", "placeholder", "k9_out")
        ids = [a for a in args[1:] if not a.startswith("--") and a != value("--k9-out")]
        ids = ids or sorted(os.path.basename(p)[:-len("_hunyuan.glb")] for p in glob.glob(os.path.join(HERE, "*_hunyuan.glb"))
                            if os.path.exists(os.path.join(k9_out, os.path.basename(p)[:-len("_hunyuan.glb")], "detail.glb")))
        render(args[0], ids, k9_out)

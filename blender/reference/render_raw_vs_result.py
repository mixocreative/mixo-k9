"""The picture gate: photo | low-poly wire | exported dog, per breed, three-quarter and head (D-MODEL-1).

Job: pictures a person reads to say whether a built dog is the dog its photos show (ears, eyes, face,
muzzle, chest, tail) and whether its low-poly mesh is clean. Numbers cannot say that. Two steps, one file:
  1. Blender renders the tiles from the dog file (Workbench, orthographic):
       blender -b --factory-startup placeholder/dogs.blend --python render_raw_vs_result.py -- TILES_DIR [breed-id ...] [--k9-out DIR]
     For each breed (default: every one with DIR/<id>/detail.glb; DIR defaults to ../placeholder/k9_out)
     it writes TILES_DIR/<id>_{wire,result}_{three_quarter,head}.png. The wire is <Breed>_body with its
     Multires at level 0 and its edges drawn; the result is the exported detail.glb.
  2. Plain Python (needs Pillow) joins them with the photos:
       python render_raw_vs_result.py --sheet TILES_DIR OUT.jpg [--rows 4]
     One row per breed: photo | wire | result (three-quarter: images/<id>/front-34.png), then the same
     for the head (images/<id>/head-34.png, or head-front.png where BAD_PHOTOS rules head-34 out).
     With --rows N it also writes OUT-1.jpg, OUT-2.jpg ... of N breeds each, big enough to read.
Trap: the camera is set from the RESULT's size and used for the wire too, so the two line up.
Trap: the result is the exported detail.glb, not the mesh in dogs.blend: what the app will load.
Trap: a photo's camera is not ours; the views are near the photos' (front-left three-quarter, the
dog's left side towards the camera), not the same.
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = ("three_quarter", "head")
PHOTO = {"three_quarter": ("front-34",), "head": ("head-34", "head-front")}


def photo_of(breed, view):
    """The photo a view is read against: the first of PHOTO[view] that exists and is not ruled out."""
    sys.path.insert(0, HERE)
    from silhouette_iou import BAD_PHOTOS
    for name in PHOTO[view]:
        path = os.path.join(HERE, "images", breed, f"{name}.png")
        if os.path.exists(path) and name not in BAD_PHOTOS.get(breed, {}):
            return path
    return None


def sheet(tiles, out, rows):
    from PIL import Image, ImageDraw
    ids = sorted({os.path.basename(p).split("_result_")[0] for p in glob.glob(os.path.join(tiles, "*_result_head.png"))})
    w, h, label = 400, 330, 16

    def row(breed):
        strip = Image.new("RGB", (w * 6, h + label), "white")
        for v, view in enumerate(VIEWS):
            photo = photo_of(breed, view)
            tiles_ = [photo] + [os.path.join(tiles, f"{breed}_{kind}_{view}.png") for kind in ("wire", "result")]
            for i, path in enumerate(tiles_):
                if path:
                    im = Image.open(path).convert("RGB")
                    im.thumbnail((w, h))
                    strip.paste(im, (v * 3 * w + i * w + (w - im.width) // 2, label + (h - im.height) // 2))
        ImageDraw.Draw(strip).text((4, 2), f"{breed}:  photo | low-poly wire | exported dog (three-quarter)      photo | wire | dog (head)", fill="black")
        return strip

    def join(strips, path):
        page = Image.new("RGB", (w * 6, (h + label) * len(strips)), "white")
        for i, strip in enumerate(strips):
            page.paste(strip, (0, i * (h + label)))
        page.save(path, quality=88)

    strips = [row(breed) for breed in ids]
    join(strips, out)
    for n in range(0, len(strips), rows or len(strips)):
        if rows:
            join(strips[n:n + rows], f"{os.path.splitext(out)[0]}-{n // rows + 1}.jpg")
    print(f"{len(ids)} breeds -> {out}")


def dog_body(breed):
    """<Breed>_body of the dog whose package folder is `breed` (the Labrador's is labrador)."""
    import bpy
    for obj in bpy.data.objects:
        if obj.name.endswith("_body") and obj.type == "MESH":
            name = obj.name[:-len("_body")].replace("_PLACEHOLDER", "")
            if name.lower().replace(" ", "-") == breed:
                return obj
    return None


def render(tiles, ids, k9_out):
    import bpy
    from mathutils import Vector
    os.makedirs(tiles, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 800, 660
    shading = scene.display.shading
    shading.light, shading.color_type, shading.single_color, shading.show_cavity = "STUDIO", "OBJECT", (0.62, 0.6, 0.57), True
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.75, 0.75, 0.75)
    data = bpy.data.cameras.new("c")
    data.type = "ORTHO"
    cam = bpy.data.objects.new("c", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    for breed in ids:
        body = dog_body(breed)
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(k9_out, breed, "detail.glb"))
        result = [o for o in set(bpy.data.objects) - before if o.type == "MESH" and not o.name.startswith("Icosphere")]
        for obj in result:
            for poly in obj.data.polygons:
                poly.use_smooth = True
            obj.color = (0.62, 0.6, 0.57, 1)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ v.co for o in result for v in o.data.vertices]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        size = max(hi - lo)
        head = Vector((0, lo.y + 0.12 * (hi.y - lo.y), lo.z + 0.82 * (hi.z - lo.z)))   # the nose is at -Y, the head high
        way = Vector((1, -1.1, 0.45)).normalized()                                      # front-left, the dog's left towards us
        shots = {"three_quarter": ((lo + hi) / 2, size * 1.1), "head": (head, size * 0.32)}
        wire = None
        if body:
            wire = body.copy()
            wire.data = body.data.copy()
            wire.modifiers.clear()                                # the low-poly mesh itself: no Multires, no Armature
            frame = wire.modifiers.new("w", "WIREFRAME")
            frame.thickness, frame.use_replace = size * 0.0015, False
            wire.color = (0.62, 0.6, 0.57, 1)
            scene.collection.objects.link(wire)
        for kind, shown in (("wire", [wire] if wire else []), ("result", result)):
            for obj in scene.objects:
                obj.hide_render = obj not in shown and obj is not cam
            if not shown:
                continue
            for view in VIEWS:
                target, scale = shots[view]
                cam.location = target + way * size * 3
                cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
                data.ortho_scale, data.clip_end = scale, size * 10
                scene.render.filepath = os.path.join(tiles, f"{breed}_{kind}_{view}.png")
                bpy.ops.render.render(write_still=True)
        for obj in result + ([wire] if wire else []):
            bpy.data.objects.remove(obj)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    value = lambda flag: args[args.index(flag) + 1] if flag in args else None
    if "--sheet" in args:
        at = args.index("--sheet")
        sheet(args[at + 1], args[at + 2], int(value("--rows") or 0))
    else:
        k9_out = value("--k9-out") or os.path.join(HERE, "..", "placeholder", "k9_out")
        ids = [a for a in args[1:] if not a.startswith("--") and a != value("--k9-out")]
        ids = ids or sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(k9_out, "*", "detail.glb")))
        render(args[0], ids, k9_out)

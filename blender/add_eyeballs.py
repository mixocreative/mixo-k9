"""Put eyeballs behind the eye slits an owner modelled into a hand cage (D-HANDWORK-1), and move the eye bones to them.

The owner builds the eyes as closed almond slits in the skin ("without eye", Dachshund 2026-12-16), like the mouth cut.
This script finds each slit from the cage itself, makes one all-quad ball per eye (a spherified subdivided cube: the
owner's rule is quads everywhere), sits it in the socket with its front just out of the skin round the slit, and skins
it rigidly to eye.L/R.

  blender -b --factory-startup <rigged.blend> --python blender/add_eyeballs.py -- "<Breed>" <out.blend>
<rigged.blend> is rig_handwork.py's output (`<Breed>_cage` skinned to `<Breed>_rig`, eye bones already near the eyes by
fit_rig_to_cage's head map). Prints one EYES json line.
Traps:
  - The slit is found as the most sunken vertices (umbrella offset along the normal) within SEARCH_MM of the mapped
    eye bone; a deep mouth corner or ear root nearer the guess would win, so the guess must come from the fitted rig.
  - The ball is a separate object: no vertex of the owner's skin is moved or added.
"""
import json
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

SEARCH_MM = 45.0      # the slit is looked for this close to the fitted eye bone
DEEP_COUNT = 6        # the slit's centre: the mean of this many most sunken vertices
RADIUS_SHARE = 0.45   # ball radius = this share of the slit's length, clamped to RADIUS_MM
RADIUS_MM = (5.0, 20.0)
PROUD_MM = -3.0       # the ball's front sits this far from the skin round the slit (the rim); +1 bulged out of the Dachshund's head


NO_SOCKET_RADIUS_MM = 8.5   # --photo: the ball's radius (the Dachshund's from its carved slit, 2026-12-16)
NO_SOCKET_PROUD_MM = 1.0    # --photo: the ball's front stands this far out of the skin, so it shows without a socket
PHOTO_SEARCH_MM = 35.0     # --photo: the carved hollow is looked for this close to the photo's eye mark
PHOTO_NEAR_MM = 8.0         # --photo: skin within this (side plane) of the mapped eye gives its depth and normal


def find_slit(co, normals, edges, guess, search_mm=SEARCH_MM):
    """(centre, outward normal, length, rim height above the slit's floor) of the eye slit nearest `guess` on the dog's +x side."""
    nb = [[] for _ in co]
    for a, b in edges:
        nb[a].append(b)
        nb[b].append(a)
    sunk = np.array([(co[i] - co[n].mean(axis=0)) @ normals[i] if n else 0.0 for i, n in enumerate(nb)])
    near = np.where((np.linalg.norm(co - guess, axis=1) < search_mm) & (co[:, 0] > 0))[0]
    assert len(near) > DEEP_COUNT, f"no cage vertices within {search_mm} mm of the eye bone at {guess}"
    deep = near[np.argsort(sunk[near])[:DEEP_COUNT]]
    centre = co[deep].mean(axis=0)
    rim = np.linalg.norm(co - centre, axis=1) < 15.0
    out = normals[rim].mean(axis=0)
    out /= np.linalg.norm(out)
    slit = near[sunk[near] < 0.5 * sunk[deep].min()]
    length = max(float(np.linalg.norm(co[slit][:, None] - co[slit][None], axis=2).max()), 2 * RADIUS_MM[0])
    rim_level = float(((co[rim] - centre) @ out).max())          # how far the rim stands out of the slit's floor
    return centre, out, length, rim_level


def quad_ball(name, centre, radius):
    """An all-quad sphere: a cube subdivided 3 times, every vertex pushed to the radius."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    for v in bm.verts:
        v.co = Vector(centre) + v.co.normalized() * radius
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    for p in me.polygons:
        p.use_smooth = True
    return obj


def eye_from_photo(co, normals, bones_json):
    """(centre on the skin, outward) of the left eye from the side photo's eye mark, for a cage with no carved socket:
    the photo maps onto the cage by the outline boxes (as bones_from_photo), and the eye sits on the outermost skin
    there (x > 0)."""
    px = json.load(open(bones_json))
    x0, y0, x1, y1 = px["_bbox"]
    ex, ey = px["_eye.L"]
    y = co[:, 1].min() + (ex - x0) / (x1 - x0) * np.ptp(co[:, 1])
    z = co[:, 2].max() - (ey - y0) / (y1 - y0) * np.ptp(co[:, 2])
    near = np.where((np.hypot(co[:, 1] - y, co[:, 2] - z) < PHOTO_NEAR_MM) & (co[:, 0] > 0))[0]
    i = near[np.argmax(co[near, 0])]
    n = normals[near].mean(axis=0)
    return np.array([co[i, 0], y, z]), n / np.linalg.norm(n)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    breed, out = argv[:2]
    photo = argv[argv.index("--photo") + 1] if "--photo" in argv else None
    pin = json.load(open(argv[argv.index("--pin") + 1])) if "--pin" in argv else None
    cage, rig = bpy.data.objects[f"{breed}_cage"], bpy.data.objects[f"{breed}_rig"]
    me = cage.data
    co = np.array([v.co[:] for v in me.vertices])
    normals = np.array([v.normal[:] for v in me.vertices])
    guess = np.array(rig.data.bones["eye.L"].head_local)
    if photo:   # owner's 2026-12-17 cage: a shallow hollow, no slit; the bone guess missed it, the photo mark lands ~2 cm behind it
        skin, _ = eye_from_photo(co, normals, photo)
        centre, outward, _, rim_level = find_slit(co, normals, [tuple(e.vertices) for e in me.edges], skin, PHOTO_SEARCH_MM)
        length, radius = 0.0, NO_SOCKET_RADIUS_MM
    else:
        centre, outward, length, rim_level = find_slit(co, normals, [tuple(e.vertices) for e in me.edges], guess)
        radius = float(np.clip(RADIUS_SHARE * length, *RADIUS_MM))
    # front at the rim + PROUD_MM: a ball behind the slit's floor (first try) was hidden once Subsurf closed the slit
    ball_c = centre + outward * (rim_level + (NO_SOCKET_PROUD_MM if photo else PROUD_MM) - radius)
    if pin:     # the owner's kept position (eye_pin.json): centre and outward from the pinned eye.L bone
        head, tail = np.array(pin["head"]), np.array(pin["tail"])
        ball_c, radius = head, float(np.linalg.norm(tail - head))
        outward = (tail - head) / radius
    report = {"breed": breed, "slitCentre": [round(x, 1) for x in centre], "slitLengthMm": round(length, 1),
              "radiusMm": round(radius, 1), "rimMm": round(rim_level, 1), "outward": [round(x, 3) for x in outward]}
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    flip = np.array([-1.0, 1.0, 1.0])
    for side, f in (("L", np.ones(3)), ("R", flip)):
        eb = rig.data.edit_bones[f"eye.{side}"]
        roll = eb.roll
        eb.head, eb.tail = (ball_c * f).tolist(), ((ball_c + outward * radius) * f).tolist()
        eb.roll = roll if side == "L" else -roll
    bpy.ops.object.mode_set(mode="OBJECT")
    for side, f in (("L", np.ones(3)), ("R", flip)):
        ball = quad_ball(f"{breed}_eyeball.{side}", ball_c * f, radius)
        for coll in cage.users_collection:
            coll.objects.link(ball)
        ball.vertex_groups.new(name=f"eye.{side}").add(list(range(len(ball.data.vertices))), 1.0, "REPLACE")
        ball.modifiers.new("Armature", "ARMATURE").object = rig
        ball.parent = rig
    bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
    print("EYES " + json.dumps(report))


main()

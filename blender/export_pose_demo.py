"""Exports a rigged hand-cage dog as one GLB with a clip per test pose and face, for tools/pose-demo (the owner clicks
through them to spot bad deformation). Run on a finished build (mouth_parts output):

    blender -b --factory-startup <dog_mouth.blend> --python blender/export_pose_demo.py -- <Breed> <out.glb>

Poses are written the way an animator thinks of them: the hips' drop and tilt, paws planted at targets (solved by
temporary IK, then frozen into plain bone rotations so the GLB needs no constraints), and FK turns for the rest.
Faces only key face bones, so the page plays a pose and a face together. TRAP: a clip keys only its own bones; the
page must return the skeleton to rest before applying one, or the last pose's leftovers stay.
Signs (this rig, bone-local X lateral): pelvis -X lifts the front (about the shoulders: drops the rump); jaw -X opens; ear.01.L (-10, 0, +43) lifts.
"""
import math
import sys

import bpy
from mathutils import Euler, Matrix, Vector

FRONT = ("front_pastern", 3)   # IK bone and chain length: pastern, forearm, upper arm
HIND = ("hind_pastern", 3)     # pastern, shin, thigh
HOCK = ("shin", 2)             # shin, thigh: plants the hock; pastern and paw are aimed after (see "aim_after")

# name: {"hips": (drop_mm, tilt_deg[, pivot]), "chest": lift_mm (curls the loin to put the shoulders there),
# "sideways": {bone: deg} bends the back into a C about the up axis, "paws": {"front.L"|"hind.L"|"hock.L": (dy, dz) from rest},
# "aim_after": aims applied once the IK has placed the legs, "fk": {bone: (x, y, z) deg}}
# Tight folds (lie, scratch, beg) are FK: a 3-bone IK flips the hock up when the leg must fold hard. Sit plants
# the hock with a 2-bone IK (thigh, shin) started from the folded aims, then aims the pastern and paw ("aim_after").
# Paw offsets are along the body (y, - = forward) and up (z); a planted paw is dz 0. The tilt turns the body about
# `pivot`: "shoulder" keeps the chest where it stands (sit: the rump goes down), "hip" keeps the rump (beg), and the
# drop then lowers that point.
# tail.01 carries on down the tipped rump and tail.02 takes the rest of the bend: all of it at the root pinched
# the skin there in sit (owner, 2026-12-17)
TAIL_DOWN = {"tail.01": (230,), "tail.02": (195,), "tail.03": (180,), "tail.04": (180,), "tail.05": (180,)}

TAIL_FLAT = {f"tail.0{i}": (178,) for i in range(1, 6)}


def beg_arm(side):
    """A begging foreleg: upper arm down the chest, forearm forward, wrist and paw hanging (photos)."""
    return {f"upper_arm.{side}": (-82, 0.15), f"forearm.{side}": (-40, 0.05), f"front_pastern.{side}": (-90,), f"front_paw.{side}": (-100,)}


def lying_arm(side):
    """A lying foreleg: upper arm back to the elbow on the floor, forearm and paw flat forward."""
    return {f"upper_arm.{side}": (-150,), f"forearm.{side}": (-3,), f"front_pastern.{side}": (-3,), f"front_paw.{side}": (-5,)}


HIND_PAW_FLAT = -19   # deg: the hind paw bone's slope in stand, which lays its pad flat when the toe joint is at
# stand height (15 mm), so it goes with a planted hock ("hock" paws + planted_feet). On a hand-aimed folded leg the
# toe joint sat lower and this slope sank the pads 20 mm into the floor.


def lay_flat(rig, names):
    """Gives each named paw its rest orientation (slope AND roll) at wherever its joint now is: a planted paw lies as
    in stand. TRAP: re-aiming only the slope keeps the roll the IK or a chest twist left, and the inner pad edge sank
    8-10 mm into the floor (scratch, look back) though the bone tip was right."""
    for name in names:
        pb = rig.pose.bones[name]
        m = rig.data.bones[name].matrix_local.copy()
        m.translation = pb.matrix.translation
        pb.matrix = m
        bpy.context.view_layer.update()


def hind_folded(side, thigh=-40):
    """A sitting hind leg as the photos show it: thigh forward and a little out, shin back, hock and paw flat."""
    return {f"thigh.{side}": (thigh, 0.25), f"shin.{side}": (192,), f"hind_pastern.{side}": (0,), f"hind_paw.{side}": (0,)}


SIT_HOCK = (-90, -27)   # hock from rest (forward, down) mm: under the hip at stand toe-joint height (15), knee forward
# TRAP: the hock and toe joint ride ~15 mm above the floor, as in stand; planting the hock at 5 sank the pad 18 mm in
LIE_HOCK = (-60, -30)   # lying: hock beside the hip on the floor, feet forward along the body


def planted_feet(sides):
    """Pastern level and paw at its stand slope, toes forward: the folded hind foot as it lies on the floor."""
    return {f"{b}.{s}": (a,) for b, a in (("hind_pastern", 0), ("hind_paw", HIND_PAW_FLAT)) for s in sides}


SIT_FEET = planted_feet("LR")
SITTING = {"hips": (78, -60, "hip"), "chest": 12}   # rump down, loin curled, chest up on straight forelegs

POSES = {
    "stand": {},
    "walk": {"paws": {"front.L": (-45, 30), "hind.R": (35, 25)}, "fk": {"tail.01": (0, 0, 15), "head": (8, 0, 0)}},
    "give_paw": {"paws": {"front.L": (-70, 60)}, "fk": {"head": (0, 18, 0)}},
    # hocks by IK onto the floor under the hip, feet flat forward (owner's circle): aims alone left the folded leg
    # in the air; the folded aims stay as the IK's starting shape so the knee bends forward, not back
    "sit": {**SITTING, "paws": {"front.L": (20, 0), "front.R": (20, 0), "hock.L": SIT_HOCK, "hock.R": SIT_HOCK},
            "fk": {"neck.01": (-5, 0, 0)}, "aim_after": SIT_FEET,
            "aim": {**TAIL_DOWN, **hind_folded("L"), **hind_folded("R")}},
    "lie_down": {"hips": (76, 0), "ease_tail": True,   # elbows and hocks on the floor, forearms forward, tail lies flat
                 "paws": {"hock.L": LIE_HOCK, "hock.R": LIE_HOCK}, "aim_after": SIT_FEET,
                 "aim": {**TAIL_FLAT, **hind_folded("L", -45), **hind_folded("R", -45), **lying_arm("L"), **lying_arm("R")}},
    "play_bow": {"hips": (9, 14, "hip"),   # hips dropped 9 mm: at 0 the whole dog floated 6.6 mm off the floor
                 "paws": {"front.L": (-80, 0), "front.R": (-80, 0)}, "fk": {"tail.01": (-25, 0, 0)}},
    "beg": {"hips": (82, -85, "hip"), "fk": {"neck.01": (45, 0, 0), "head": (20, 0, 0)},   # upright, elbows to the chest, paws hanging
            "paws": {"hock.L": SIT_HOCK, "hock.R": SIT_HOCK}, "aim_after": SIT_FEET,
            "aim": {**TAIL_DOWN, **hind_folded("L"), **hind_folded("R"), **beg_arm("L"), **beg_arm("R")}},
    "look_back": {"flat": ["front_paw.L", "front_paw.R"],   # the chest turn rolled the front pads into the floor
                  "fk": {"spine.03": (0, 0, 12), "spine.04": (0, 0, 15), "neck.01": (0, 0, 30), "neck.02": (0, 0, 25)}},
    "scratch": {**SITTING, "paws": {"front.L": (20, 0), "front.R": (20, 0), "hock.R": SIT_HOCK}, "aim_after": planted_feet("R"),
                # a dachshund's back is twice its leg: it bends into a C so the head comes back to the scratching foot
                "sideways": {"spine.02": 6, "spine.03": 4, "neck.01": 40, "neck.02": 30, "head": 15},
                "aim": {**TAIL_DOWN, **hind_folded("R"), "thigh.L": (25, 0.6), "shin.L": (-110, 0.4), "hind_pastern.L": (20, 0.3), "hind_paw.L": (35, 0.2)}},
}
FACES = {
    "neutral": {},
    "mouth_open": {"jaw": (-25, 0, 0)},
    "pant": {"jaw": (-30, 0, 0), "tongue.03": (-6, 0, 0), "tongue.04": (-12, 0, 0)},   # more bend sank the tongue into the jaw
    "alert_ears": {"ear.01.L": (-10, 0, 43), "ear.01.R": (-10, 0, -43), "ear.02.L": (0, 0, -20), "ear.02.R": (0, 0, 20)},
    "one_ear_up": {"ear.01.L": (-10, 0, 55), "ear.02.L": (0, 0, -25)},   # ear.02 Z+85 twisted the flap at its root
    "head_tilt": {"head": (0, 25, 0), "ear.01.R": (0, 0, -15), "ear.01.L": (0, 0, 18)},   # L ear swings out of the neck
    "look_left": {"eye.L": (0, 0, 20), "eye.R": (0, 0, 20)},
    "look_right": {"eye.L": (0, 0, -20), "eye.R": (0, 0, -20)},
}

SCAPULA_SHARE = 0.35   # same share as bones_from_photo's auto-scapula driver
LOIN = ("spine.01", "spine.02", "spine.03")   # the bones a sitting dog curls; the thorax (spine.04) stays stiff


def to_rest(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location, pb.rotation_quaternion, pb.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
    bpy.context.view_layer.update()


def apply_fk(rig, fk):
    for name, deg in fk.items():
        pb = rig.pose.bones.get(name)
        if pb:
            pb.rotation_quaternion = Euler([math.radians(a) for a in deg], "XYZ").to_quaternion()


def apply_aim(rig, aims):
    """Points each named bone along a side-view direction: angle in degrees from forward-horizontal (0 forward,
    90 up, 180 back, -90 down), optional splay as the sideways share. Parents first, so a child aims from where its
    parent left it. Hand-set joint angles left the dachshund's short hind feet floating or crushed under the thigh
    (owner screenshots, 2026-12-17); a sitting dog is easier to describe as directions: thigh forward, shin back,
    hock and paw flat on the ground."""
    for name in sorted(aims, key=lambda n: len(rig.pose.bones[n].parent_recursive)):
        pb = rig.pose.bones[name]
        a, *splay = aims[name]
        side = 1 if name.endswith(".L") else -1
        d = Vector(((splay[0] if splay else 0) * side, -math.cos(math.radians(a)), math.sin(math.radians(a)))).normalized()
        m = pb.matrix.copy()
        q = (m.to_3x3() @ Vector((0, 1, 0))).rotation_difference(d)
        r = q.to_matrix().to_4x4() @ m.to_3x3().to_4x4()
        r.translation = m.translation
        pb.matrix = r
        bpy.context.view_layer.update()


TAIL_EASE = 3   # the tail's turn off the pelvis is spread evenly over this many root bones


def ease_tail(rig, aims):
    """Rewrites the tail aims so tail.01..tail.0<TAIL_EASE> share the turn from where the pelvis carries the tail to
    the direction asked for the last eased bone. TRAP: aiming tail.01 straight at the floor turned it 68 deg off the
    pelvis in sit (154 in beg) over 29 mm of tail, and no weighting hides that fold (owner: 'tail still tear apart',
    2026-12-17). Returns a new aims dict; call it after the hips are set and before apply_aim.
    Only for tails that stay off the floor: where the root sits on the floor (sit, beg) lift_tail_off_floor tipped
    the eased tail up into the air, and in beg the shortest turn swung it forward under the dog. There tail_root's
    half turn (follow_helpers) carries the fold."""
    eased = [f"tail.0{k}" for k in range(1, TAIL_EASE + 1)]
    given = [n for n in eased if n in aims]
    if not given:
        return aims
    target = aims[given[-1]][0]
    d = rig.pose.bones["tail.01"].matrix.to_3x3() @ Vector((0, 1, 0))
    start = math.degrees(math.atan2(d.z, -d.y))
    turn = (target - start + 180) % 360 - 180
    return {**aims, **{n: (start + turn * k / TAIL_EASE,) for k, n in enumerate(eased, 1)}}


def turn_about_side(pb, deg, axis="X"):
    """Turns one pose bone about a rig axis through its head: X (side) tips a forward bone down when positive,
    Z (up) swings it toward the dog's right. World axes, because the spine bones' own rolls differ (spine.01's X
    points up)."""
    m = pb.matrix.copy()
    head = m.translation.copy()
    pb.matrix = Matrix.Translation(head) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-head) @ m
    bpy.context.view_layer.update()


def curl_loin(rig, lift):
    """Curls the loin so the shoulders end `lift` mm above their standing height, found by bisection. A dachshund
    sits with a curved back: the rump tucks to the floor while the chest stays up on straight forelegs. Tilting the
    body as one plank to the photos' ~40 degrees sank the rump through the floor and crushed the hind legs into a lump
    (owner screenshots, 2026-12-17)."""
    pbs = [rig.pose.bones[n] for n in LOIN]
    keep = [pb.rotation_quaternion.copy() for pb in pbs]
    goal = rig.data.bones["upper_arm.L"].head_local.z + lift
    lo, hi = -90.0, 90.0
    for _ in range(24):
        mid = (lo + hi) / 2
        for pb, q in zip(pbs, keep):
            pb.rotation_quaternion = q
        bpy.context.view_layer.update()
        for pb in pbs:
            turn_about_side(pb, mid / len(pbs))
        if rig.pose.bones["upper_arm.L"].head.z > goal:
            lo = mid
        else:
            hi = mid


def add_scapula_share(rig, frozen):
    """Bakes the auto-scapula (SCAPULA_SHARE of the upper arm's swing) into the frozen pose: drivers do not travel in a
    GLB, and without it a lifted foreleg came out from under the chest (owner screenshot, give paw)."""
    for side in ("L", "R"):
        sc, ua = rig.pose.bones[f"scapula.{side}"], rig.pose.bones[f"upper_arm.{side}"]
        rest_local = ua.bone.parent.matrix_local.inverted() @ ua.bone.matrix_local
        local = (frozen[sc.name] @ rest_local).inverted() @ frozen[ua.name]
        angle = local.to_euler("XYZ").x * SCAPULA_SHARE
        m = frozen[sc.name]
        head = m.translation.copy()
        delta = Matrix.Translation(head) @ Matrix.Rotation(angle, 4, m.to_3x3().col[0].normalized()) @ Matrix.Translation(-head)
        for b in [sc] + list(sc.children_recursive):
            frozen[b.name] = delta @ frozen[b.name]


TAIL_SKIN_MM = 14.0   # tail bone to underside skin; the chain is kept this far above the floor (z 0)


def lift_tail_off_floor(rig, frozen):
    """No tail bone ends below the floor, in any pose (owner, 2026-12-17: 'tail should never exture floor'; the
    sit tail sank 16 mm into it and the page's floor, set at the lowest point, then hung the paws in the air).
    Each tail bone, parent first, is tipped up about its head just enough; the bones after it ride along."""
    mw = rig.matrix_world
    names = [b.name for b in rig.data.bones if b.name.startswith("tail.")]
    for k, name in enumerate(names):
        length = rig.data.bones[name].length
        h = mw @ frozen[name].translation
        t = mw @ (frozen[name] @ Vector((0, length, 0)))
        if t.z >= TAIL_SKIN_MM:
            continue
        d = t - h
        flat = Vector((d.x, d.y, 0)).normalized() if d.xy.length > 1e-6 else Vector((0, 1, 0))
        rise = max(-0.95, min(0.95, (TAIL_SKIN_MM - h.z) / (d.length or 1)))   # sine of the new slope
        want = flat * math.sqrt(1 - rise * rise) + Vector((0, 0, rise))
        turn = d.normalized().rotation_difference(want).to_matrix().to_4x4()
        world = Matrix.Translation(h) @ turn @ Matrix.Translation(-h)
        delta = mw.inverted() @ world @ mw
        for other in names[k:]:
            frozen[other] = delta @ frozen[other]


# helper: (bone it follows, share). Each helper sits between its parent (the body) and that bone; 0.5 = halfway.
# paint_weights gives each one the middle of the skin blend; tools/pose-demo/main.ts FOLLOW holds the same table.
FOLLOW = {"tail_root": ("tail.01", 0.5),
          "breast.L": ("upper_arm.L", 0.5), "breast.R": ("upper_arm.R", 0.5),
          "haunch.L": ("thigh.L", 0.5), "haunch.R": ("thigh.R", 0.5)}


def follow_helpers(rig, frozen):
    """Puts each helper bone part way between where its body parent carries it and where its leader bone would carry
    it (rotation slerped, position lerped), so the skin it owns bends in two half steps: tail_root at the tail root,
    breast.* at the armpit, haunch.* at the groin. The demo page applies the same rule every frame."""
    bones = rig.data.bones
    for helper, (leader, share) in FOLLOW.items():
        if helper not in frozen or leader not in frozen:
            continue
        rest = bones[helper].matrix_local
        body = bones[helper].parent.name
        carried = frozen[body] @ bones[body].matrix_local.inverted() @ rest
        led = frozen[leader] @ bones[leader].matrix_local.inverted() @ rest
        m = carried.to_quaternion().slerp(led.to_quaternion(), share).to_matrix().to_4x4()
        m.translation = carried.translation.lerp(led.translation, share)
        frozen[helper] = m


def pose_frozen(rig, spec):
    """Sets one pose and returns {bone: matrix} with every constraint's effect included."""
    to_rest(rig)
    drop, tilt, *pivot = spec.get("hips", (0, 0))
    pv = rig.pose.bones["pelvis"]
    anchor = {"shoulder": "upper_arm.L", "hip": "thigh.L"}.get(pivot[0] if pivot else "", "pelvis")
    rest = rig.data.bones[anchor].head_local.copy()
    pv.rotation_quaternion = Euler((math.radians(tilt), 0, 0), "XYZ").to_quaternion()
    bpy.context.view_layer.update()
    m = pv.matrix.copy()
    m.translation += rest - rig.pose.bones[anchor].head - Vector((0, 0, drop))
    pv.matrix = m
    apply_fk(rig, spec.get("fk", {}))
    bpy.context.view_layer.update()
    if "chest" in spec:
        curl_loin(rig, spec["chest"])
    for name, deg in spec.get("sideways", {}).items():   # parents listed first
        turn_about_side(rig.pose.bones[name], deg, "Z")
    aims = spec.get("aim", {})
    apply_aim(rig, ease_tail(rig, aims) if spec.get("ease_tail") else aims)
    added = []
    for limb, (dy, dz) in spec.get("paws", {}).items():
        kind, side = limb.split(".")
        bone, chain = {"front": FRONT, "hind": HIND, "hock": HOCK}[kind]
        pb = rig.pose.bones[f"{bone}.{side}"]
        rest_tip = rig.data.bones[pb.name].tail_local
        target = Vector((rest_tip.x, rest_tip.y + dy, rest_tip.z + dz))
        empty = bpy.data.objects.new(f"ik_{limb}", None)
        bpy.context.scene.collection.objects.link(empty)
        empty.location = rig.matrix_world @ target
        c = pb.constraints.new("IK")
        c.target, c.chain_count, c.use_stretch = empty, chain, False
        added.append((pb, c, empty))
    bpy.context.view_layer.update()
    apply_aim(rig, spec.get("aim_after", {}))   # bones past an IK chain, set where the IK left their parent
    planted = [f"front_paw.{l[6:]}" for l, (dy, dz) in spec.get("paws", {}).items() if l.startswith("front.") and dz == 0]
    lay_flat(rig, planted + spec.get("flat", []))
    frozen = {pb.name: pb.matrix.copy() for pb in rig.pose.bones}
    add_scapula_share(rig, frozen)
    lift_tail_off_floor(rig, frozen)
    follow_helpers(rig, frozen)
    for pb, c, empty in added:
        pb.constraints.remove(c)
        bpy.data.objects.remove(empty)
    return frozen


def key_matrices(rig, frozen, name):
    """Writes the frozen pose into bone transforms, parent first, and keys it as its own action."""
    to_rest(rig)
    for pb in sorted(rig.pose.bones, key=lambda p: len(p.parent_recursive)):
        pb.matrix = frozen[pb.name]
        bpy.context.view_layer.update()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data_create().action = act
    for pb in rig.pose.bones:
        for path in ("location", "rotation_quaternion", "scale"):
            pb.keyframe_insert(path, frame=1)
    # TRAP: no NLA track here; a live strip overrides the next pose's bones while it is being built
    rig.animation_data.action = None


def owner_poses(rig, path, rig_name, prefix):
    """Reads the poses the owner made in Blender: appends their rig (with its actions) from path, and for each action
    named prefix+<pose> returns the bone matrices Blender evaluates there, IK controls and helper constraints included.
    Returns {pose: frozen}. Refuses a rig whose rest bones differ from ours by more than 0.5 mm (another skeleton).
    Side effect: the appended rig is removed again."""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [rig_name]
        dst.actions = [n for n in src.actions if n.startswith(prefix)]   # only the assigned one comes with the rig
    theirs = dst.objects[0]   # TRAP: keep this handle; looking the name up again can find another object
    bpy.context.scene.collection.objects.link(theirs)
    ours = rig.data.bones
    off = max((ours[b.name].head_local - b.head_local).length for b in theirs.data.bones if b.name in ours)
    assert off < 0.5, f"{rig_name} in {path} is a different skeleton (rest bones {off:.1f} mm apart)"
    poses = {}
    for act in dst.actions:
        theirs.animation_data.action = act
        if act.slots:
            theirs.animation_data.action_slot = act.slots[0]
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        poses[act.name[len(prefix):]] = {pb.name: theirs.pose.bones[pb.name].matrix.copy() for pb in rig.pose.bones}
    bpy.data.objects.remove(theirs)
    return poses


def owner_shape_keys(cage, path, cage_name):
    """Copies the owner's corrective shape keys (e.g. fix_tail_sit) from cage_name in path onto our cage by vertex
    index, so the GLB carries them as morph targets; the page drives them (tools/pose-demo FIXES).
    Refuses a mesh whose vertex count or rest positions differ (another topology). Side effect: adds keys to cage."""
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [cage_name]
    theirs = dst.objects[0]   # TRAP: keep this handle; the owner's file uses our names too (2026-12-17 incident)
    keys = theirs.data.shape_keys
    n = len(cage.data.vertices)
    assert len(theirs.data.vertices) == n, f"{cage_name} has {len(theirs.data.vertices)} vertices, ours {n}"
    if keys:
        basis = keys.reference_key
        off = max((basis.data[i].co - cage.data.vertices[i].co).length for i in range(n))
        assert off < 0.5, f"{cage_name} rest shape is {off:.1f} mm from ours"
        if not cage.data.shape_keys:
            cage.shape_key_add(name="Basis", from_mix=False)
        for kb in keys.key_blocks:
            if kb == basis:
                continue
            new = cage.shape_key_add(name=kb.name, from_mix=False)
            for i in range(n):
                new.data[i].co = cage.data.vertices[i].co + (kb.data[i].co - basis.data[i].co)
    rig = theirs.parent
    bpy.data.objects.remove(theirs)
    if rig and rig.users == 0:
        bpy.data.objects.remove(rig)
    return [kb.name for kb in keys.key_blocks[1:]] if keys else []


def own_poses(rig, prefix):
    """Reads the poses keyed on this file's own rig (the owner's dachshund.blend, opened as a throwaway copy): each
    action named prefix+<pose> evaluated with its IK and helper constraints. Then makes the rig plain for the GLB:
    every constraint and driver removed, the ctrl_ and MCH- bones deleted, every action dropped (so the baked clips get
    clean pose_* names). Returns {pose: frozen}. Side effect: all of the above; never save the file afterwards."""
    poses = {}
    for act in [a for a in bpy.data.actions if a.name.startswith(prefix)]:
        rig.animation_data.action = act
        if act.slots:
            rig.animation_data.action_slot = act.slots[0]
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.update()
        poses[act.name[len(prefix):]] = {pb.name: pb.matrix.copy() for pb in rig.pose.bones}
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    for d in list(rig.animation_data.drivers):
        rig.animation_data.drivers.remove(d)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in [b for b in rig.data.edit_bones if b.name.startswith(("ctrl_", "MCH-"))]:
        rig.data.edit_bones.remove(eb)
    bpy.ops.object.mode_set(mode="OBJECT")
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    return poses


def bake_subsurf_keeping_keys(obj):
    """The glTF exporter drops shape keys when it applies a Subsurf, so for a mesh with shape keys this applies the
    Subsurf itself: one subdivided mesh for the rest shape, and each key re-subdivided from its own shape.
    Side effect: replaces obj.data and removes its SUBSURF modifiers; vertex groups carry over through the subdivision."""
    subs = [m for m in obj.modifiers if m.type == "SUBSURF"]
    if not obj.data.shape_keys or not subs:
        return
    others = [m for m in obj.modifiers if m.type != "SUBSURF" and m.show_viewport]
    for m in others:
        m.show_viewport = False
    for m in subs:   # TRAP: the owner keeps Subsurf off in the viewport for speed; the bake reads the viewport result
        m.show_viewport, m.levels = m.show_render, m.render_levels
    blocks = obj.data.shape_keys.key_blocks
    def subdivided(key_name):
        for kb in blocks:
            kb.value = 1.0 if kb.name == key_name else 0.0
        bpy.context.view_layer.update()
        return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()),
                                               preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    base = subdivided(None)
    shapes = {kb.name: subdivided(kb.name) for kb in blocks[1:]}
    obj.shape_key_clear()
    obj.data = base
    for m in subs:
        obj.modifiers.remove(m)
    for m in others:
        m.show_viewport = True
    obj.shape_key_add(name="Basis", from_mix=False)
    for name, me in shapes.items():
        kb = obj.shape_key_add(name=name, from_mix=False)
        kb.data.foreach_set("co", [c for v in me.vertices for c in v.co])
        bpy.data.meshes.remove(me)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    taken, frm = {}, None
    if "--from" in args:   # --from <owner.blend> <rig object> <action prefix>: the owner's Blender poses win
        i = args.index("--from")
        frm, args = args[i + 1:i + 4], args[:i] + args[i + 4:]
    own = None
    if "--own" in args:   # --own <action prefix>: this file is the owner's; its rig's own poses win (see own_poses)
        i = args.index("--own")
        own, args = args[i + 1], args[:i] + args[i + 2:]
    breed, out = args[:2]
    library = args[2] if len(args) > 2 else None   # optional .blend that keeps the baked actions for Blender's pose library
    rig = bpy.data.objects[f"{breed}_rig"]
    if own:
        taken = own_poses(rig, own)
        print("POSE_DEMO own poses", sorted(taken))
        bake_subsurf_keeping_keys(bpy.data.objects[f"{breed}_cage"])
    if frm:
        taken = owner_poses(rig, *frm)
        print("POSE_DEMO owner poses", sorted(taken))
        cage = bpy.data.objects[f"{breed}_cage"]   # ours: this runs on the build file, not the owner's
        print("POSE_DEMO owner shape keys", owner_shape_keys(cage, frm[0], frm[1].replace("_rig", "_cage")))
        bake_subsurf_keeping_keys(cage)
    for pb in rig.pose.bones:   # drivers do not travel in a GLB; the auto-scapula is a Blender-side helper
        for path in ("rotation_euler", "rotation_quaternion"):
            pb.driver_remove(path)
    bpy.context.view_layer.objects.active = rig
    for name, spec in POSES.items():
        key_matrices(rig, taken.get(name) or pose_frozen(rig, spec), f"pose_{name}")
    for name, fk in FACES.items():
        to_rest(rig)
        apply_fk(rig, fk)
        bpy.context.view_layer.update()
        face_bones = set(fk) or {"jaw"}
        act = bpy.data.actions.new(f"face_{name}")
        act.use_fake_user = True
        rig.animation_data.action = act
        for b in face_bones:
            rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=1)
        rig.animation_data.action = None
    to_rest(rig)
    if library:
        bpy.ops.wm.save_as_mainfile(filepath=library, copy=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [rig] + [o for o in bpy.data.objects if o.parent is rig]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out, use_selection=True, export_apply=True, export_animations=True,
                              export_animation_mode="ACTIONS", export_skins=True, export_yup=True)
    print("POSE_DEMO", {"out": out, "poses": list(POSES), "faces": list(FACES)})


if __name__ == "__main__":
    main()

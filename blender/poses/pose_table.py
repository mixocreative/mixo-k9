"""
THE POSE TABLE - every body pose of the catalogue, as data. No Blender in this file.
make_poses.py reads it, poses the packaged dog, renders it and writes catalogue/poses/<id>/1.json.

HOW A POSE IS WRITTEN
  bones: {bone: turn}. A turn is degrees from rest about the MODEL's axes (catalogue/README.md):
      one number          pitch about +X (across). Positive dips what points forward (a head goes
                          down) and swings what points down toward the tail (a paw goes back).
      (pitch, yaw, roll)  yaw about +Y (up): positive looks to the dog's left.
                          roll about +Z (forward): positive raises the dog's left side.
  A child bone inherits its parent's turn; its own value is added on top. For a leg seen from the
  side that means the pitches down the chain simply add up, which is how these were worked out:
      hip flexes with a NEGATIVE thigh, stifle with a POSITIVE shin, hock with a NEGATIVE hind_pastern;
      shoulder flexes with a POSITIVE upper_arm, elbow with a NEGATIVE forearm, wrist with a POSITIVE
      front_pastern. A paw lies flat when the pitches from the pelvis down to it add up to 0.
  A key ending in ".LR" is both sides: the right one gets yaw and roll mirrored.
  controls: the Pose sliders the preset starts with (src/engine/pose/rigControls.ts).
  shipped: True = the turns are the ones already in catalogue/poses/<id>/1.json (released: projects
      reference them, so they are read from the file and never rewritten from here).
  version: 2 = this replaces a released pose. Version 1 stays in its file for the projects that
      reference it and is marked retired, so the list shows this one (catalogue/README.md).

Trap: bone turns only. No bone is moved or scaled, so a pose means the same on every breed and at
every fit slider; what changes with the breed is which point ends up lowest.
`touches` and `note` are what the person is told about printing; make_poses.py measures the real
contact on the draft Labrador and refuses to write a pose whose `touches` it cannot find.
"""

# Parts a pose can rest on. make_poses.py maps each to the bones whose skin must reach the floor.
TOUCH_BONES = {
    "front paws": ("front_paw.L", "front_paw.R"),
    "left front paw": ("front_paw.L",),
    "right front paw": ("front_paw.R",),
    "hind paws": ("hind_paw.L", "hind_paw.R"),
    "left hind paw": ("hind_paw.L",),
    "right hind paw": ("hind_paw.R",),
    "rump": ("pelvis", "thigh.L", "thigh.R"),
    "hocks": ("hind_pastern.L", "hind_pastern.R"),
    "forearms": ("forearm.L", "forearm.R"),
    "chest": ("spine.03", "spine.04", "scapula.L", "scapula.R", "upper_arm.L", "upper_arm.R"),
    "belly": ("spine.01", "spine.02", "spine.03", "pelvis", "thigh.L", "thigh.R"),
    "right side": ("spine.02", "spine.03", "spine.04", "scapula.R", "thigh.R", "pelvis"),
    "back": ("spine.01", "spine.02", "spine.03", "spine.04", "pelvis"),
    "head": ("head", "snout", "jaw", "ear.01.L", "ear.01.R", "ear.02.L", "ear.02.R", "ear.03.L", "ear.03.R"),
    "tail": ("tail.01", "tail.02", "tail.03", "tail.04", "tail.05"),
}

# Sitting and lying, as the starting point of their variants.
# Sit: the trunk at about 60 degrees, the rump on the floor, the stifles up beside the belly, the hocks and
# hind paws flat under them, the front legs straight and a little forward.
SIT = {
    "pelvis": -53, "spine.01": -6, "spine.02": -6, "tail.01": 48,
    "neck.01": 43, "head": 20,
    "scapula.LR": 41, "upper_arm.LR": 14.5, "front_paw.LR": 9.5,
    "thigh.LR": -33.5, "shin.LR": 81, "hind_pastern.LR": -84, "hind_paw.LR": 92,
}
# Lie (sphinx): chest and belly down, elbows on the floor under the shoulders with the forearms flat forward,
# the stifles forward beside the belly and the hocks flat behind them.
LIE = {
    "neck.01": -10,
    "upper_arm.LR": 18, "forearm.LR": -95.5, "front_pastern.LR": 3.5, "front_paw.LR": 48,
    "thigh.LR": -9, "shin.LR": 46.5, "hind_pastern.LR": -130, "hind_paw.LR": 95.5,
}

NEEDS_BASE = "It does not stand by itself: print it on the base, or with a support under the chest."

POSES = [
    # ---- standing
    dict(id="stand", shipped=True, en="Stand", zh="站立", ja="立つ",
         touches=["front paws", "hind paws"]),
    dict(id="stand-show", en="Show stack", zh="展示站姿", ja="ショースタック",
         touches=["front paws", "hind paws"],
         note="Hind legs set back, head high.",
         bones={"neck.01": -12, "neck.02": -6, "head": 14,
                "thigh.LR": 14, "shin.LR": -8.5, "hind_pastern.LR": -5.5},
         controls={"tailLift": 0.12}),
    dict(id="stand-alert", en="Alert stand", zh="警戒站立", ja="警戒して立つ",
         touches=["front paws", "hind paws"],
         bones={"neck.01": -18, "neck.02": -10, "head": 20},
         controls={"tailLift": 0.5, "earLift": 0.6}),
    dict(id="stand-relaxed", en="Relaxed stand", zh="放鬆站立", ja="リラックスして立つ",
         touches=["front paws", "hind paws"],
         bones={"neck.01": 14, "neck.02": 4, "head": -4},
         controls={"tailLift": -0.3, "headTurn": 0.3}),
    # ---- moving
    dict(id="walk", en="Walk", zh="行走", ja="歩く",
         touches=["front paws", "left hind paw"],
         note="Mid-stride: three paws down, the right hind paw swinging forward.",
         bones={"neck.01": 8,
                "scapula.L": -8, "upper_arm.L": -12, "front_pastern.L": 10, "front_paw.L": 10,
                "scapula.R": 6, "upper_arm.R": 9.5, "front_pastern.R": -6, "front_paw.R": -8,
                "thigh.R": -24, "shin.R": 22, "hind_pastern.R": -12, "hind_paw.R": 20,
                "thigh.L": 14, "shin.L": -4, "hind_paw.L": -10},
         controls={"tailLift": 0.1}),
    dict(id="trot", en="Trot", zh="小跑", ja="トロット",
         touches=["left front paw", "right hind paw"],
         note="Two diagonal paws down. " + NEEDS_BASE,
         bones={"neck.01": -6, "head": 4,
                "scapula.L": 6, "upper_arm.L": 11, "front_pastern.L": -8, "front_paw.L": -9,
                "thigh.R": 20, "shin.R": -8, "hind_pastern.R": 8, "hind_paw.R": -20,
                "scapula.R": -8, "upper_arm.R": -22, "forearm.R": -30, "front_pastern.R": 55, "front_paw.R": 15,
                "thigh.L": -28, "shin.L": 25, "hind_pastern.L": -15, "hind_paw.L": 25},
         controls={"tailLift": 0.3}),
    dict(id="gallop", en="Gallop", zh="奔跑", ja="疾走",
         touches=["right front paw"],
         note="Full stretch, one front paw down. " + NEEDS_BASE,
         bones={"neck.01": 16, "neck.02": 4, "head": -12,
                "scapula.R": -10, "upper_arm.R": -20, "front_pastern.R": 15, "front_paw.R": 15,
                "scapula.L": -14, "upper_arm.L": -36, "forearm.L": -15, "front_pastern.L": 20, "front_paw.L": 15,
                "thigh.R": 45, "shin.R": -25, "hind_pastern.R": 50, "hind_paw.R": 40,
                "thigh.L": 38, "shin.L": -18, "hind_pastern.L": 45, "hind_paw.L": 40},
         controls={"tailLift": 0.15}),
    # ---- sitting
    dict(id="sit", version=2, en="Sit", zh="坐下", ja="おすわり",
         touches=["front paws", "hind paws", "rump"],
         bones=SIT),
    dict(id="sit-head-tilt", en="Sit, head tilted", zh="坐著歪頭", ja="おすわりで首かしげ",
         touches=["front paws", "hind paws", "rump"],
         bones={**SIT, "neck.02": (0, 0, 8), "head": (20, 0, 22)}),
    dict(id="sit-pretty", en="Sit pretty", zh="拜拜", ja="ちんちん",
         touches=["hind paws", "rump", "tail"],
         note="On its haunches with the front paws up.",
         bones={"pelvis": -57, "spine.01": -8, "spine.02": -8, "spine.03": -6, "tail.01": 51,
                "neck.01": 37, "neck.02": 20, "head": 30,
                "upper_arm.LR": 35, "forearm.LR": -95, "front_pastern.LR": 110, "front_paw.LR": 40,
                "thigh.LR": -31.5, "shin.LR": 81, "hind_pastern.LR": -81, "hind_paw.LR": 89}),
    dict(id="give-paw", en="Give paw", zh="握手", ja="お手",
         touches=["left front paw", "hind paws", "rump"],
         note="Sitting, the right front paw raised.",
         bones={**SIT, "upper_arm.R": -27, "forearm.R": -35, "front_pastern.R": 30, "front_paw.R": 10}),
    # ---- lying
    dict(id="lie", version=2, en="Lie down", zh="趴下", ja="ふせ",
         touches=["forearms", "chest", "hocks"],
         note="Sphinx: chest down, head up.",
         bones=LIE),
    dict(id="lie-head-down", en="Lying, head on paws", zh="趴著頭靠前腳", ja="ふせであごを前足に",
         touches=["forearms", "chest", "hocks", "head"],
         note="Chin on the floor between the front paws.",
         bones={**LIE, "neck.01": 58.5, "neck.02": 20, "head": -40},
         controls={"tailLift": -0.1}),
    dict(id="lie-side", en="Sleeping on its side", zh="側躺睡覺", ja="横向きで寝る",
         touches=["right side", "head"],
         note="Flat on its right side.",
         bones={"root": (0, 0, 90),
                "neck.01": (20, -7, 0), "neck.02": (5, -3, 0), "tail.01": (0, 10, 0),
                "upper_arm.R": 10, "forearm.R": -25, "front_pastern.R": 20,
                "scapula.L": (0, 0, -12), "upper_arm.L": (-5, 0, -10), "forearm.L": -20, "front_pastern.L": 25,
                "thigh.R": -15, "shin.R": 15, "hind_pastern.R": -10,
                "thigh.L": (-28, 0, -18), "shin.L": 22, "hind_pastern.L": -12}),
    dict(id="lie-curled", en="Curled up asleep", zh="蜷縮睡覺", ja="丸まって寝る",
         touches=["forearms", "chest", "hocks", "head"],
         note="Curled to its left, nose toward the tail.",
         # Trap: a loose curl on purpose. With the spine bent 70 degrees the skin inside the bend folds into
         # itself, and hand paint on the back lands a few facets off in the rebuilt export
         # (tests/slow/colour-export.slow.ts fails). Tighten it when the breed's skin holds the bend.
         bones={**LIE,
                "spine.02": (0, 10, 0), "spine.03": (0, 12, 0), "spine.04": (0, 12, 0),
                "neck.01": (43.9, 35, 0), "neck.02": (45, 30, 0), "head": (-20, 20, 0),
                "tail.01": (0, -30, 0), "tail.02": (0, -25, 0), "tail.03": (0, -30, 0),
                "tail.04": (0, -25, 0), "tail.05": (0, -25, 0), "spine.01": (0, 6, 0)}),
    dict(id="belly-up", en="Belly up", zh="翻肚", ja="へそ天",
         touches=["back", "head"],
         note="Rolled over on its back.",
         bones={"root": (-3, 0, 180),
                "neck.01": (42, 10, 0), "neck.02": 20, "head": (-20, 10, 0),
                "upper_arm.LR": 20, "forearm.LR": -110, "front_pastern.LR": 70,
                "thigh.LR": (-25, 0, 20), "shin.LR": 40, "hind_pastern.LR": -30}),
    # ---- other
    dict(id="play-bow", version=2, en="Play bow", zh="邀玩鞠躬", ja="プレイバウ",
         touches=["forearms", "hind paws"],
         note="Elbows down, rump up.",
         bones={"pelvis": 38, "neck.01": -26, "neck.02": -18, "head": 5,
                "scapula.LR": -20, "upper_arm.LR": -8, "forearm.LR": -90, "front_pastern.LR": 6, "front_paw.LR": 48,
                "thigh.LR": -38},
         controls={"tailLift": 0.3}),
    dict(id="stretch", en="Stretch", zh="伸懶腰", ja="のび",
         touches=["front paws", "hind paws"],
         note="Front legs reaching forward, rump up.",
         bones={"pelvis": 22, "neck.01": -30, "neck.02": -10, "head": 5,
                "scapula.LR": -35, "upper_arm.LR": -68.5, "forearm.LR": 27, "front_pastern.LR": 26, "front_paw.LR": 32,
                "thigh.LR": -12, "shin.LR": -6, "hind_pastern.LR": -4},
         controls={"tailLift": 0.5}),
    dict(id="howl", en="Howl", zh="嚎叫", ja="遠吠え",
         touches=["front paws", "hind paws", "rump"],
         note="Sitting, muzzle to the sky, mouth open.",
         bones={**SIT, "neck.01": 20, "neck.02": -10, "head": -2},
         controls={"jawOpen": 0.5}),
    dict(id="look-back", en="Looking back", zh="回頭看", ja="振り返り",
         touches=["front paws", "hind paws"],
         note="Standing, looking back over its left shoulder.",
         bones={"spine.03": (0, 10, 0), "spine.04": (0, 12, 0),
                "neck.01": (0, 32, 0), "neck.02": (0, 32, 0), "head": (5, 28, 0)}),
]

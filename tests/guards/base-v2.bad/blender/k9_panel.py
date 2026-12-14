# The BONE_TABLE of blender/k9_panel.py, copied for the base-v2 guard's failing fixture.
BONE_TABLE = [
    # -- body centre line
    ("root",            None,           (0, 0.00, 0.00),       (0, -0.10, 0.00)),
    ("pelvis",          "root",         (0, 0.20, 0.50),       (0, 0.30, 0.48)),
    ("spine.01",        "pelvis",       (0, 0.20, 0.50),       (0, 0.08, 0.51)),
    ("spine.02",        "spine.01",     (0, 0.08, 0.51),       (0, -0.04, 0.51)),
    ("spine.03",        "spine.02",     (0, -0.04, 0.51),      (0, -0.14, 0.52)),
    ("spine.04",        "spine.03",     (0, -0.14, 0.52),      (0, -0.22, 0.53)),
    ("neck.01",         "spine.04",     (0, -0.22, 0.53),      (0, -0.29, 0.60)),
    ("neck.02",         "neck.01",      (0, -0.29, 0.60),      (0, -0.35, 0.67)),
    ("head",            "neck.02",      (0, -0.35, 0.67),      (0, -0.45, 0.68)),
    ("snout",           "head",         (0, -0.45, 0.66),      (0, -0.56, 0.63)),
    # -- mouth: jaw hinge, then the tongue chain root to tip
    ("jaw",             "head",         (0, -0.40, 0.630),     (0, -0.54, 0.600)),
    ("tongue.01",       "jaw",          (0, -0.41, 0.625),     (0, -0.44, 0.620)),
    ("tongue.02",       "tongue.01",    (0, -0.44, 0.620),     (0, -0.47, 0.615)),
    ("tongue.03",       "tongue.02",    (0, -0.47, 0.615),     (0, -0.50, 0.610)),
    ("tongue.04",       "tongue.03",    (0, -0.50, 0.610),     (0, -0.53, 0.605)),
    # -- tail chain, root to tip
    ("tail.01",         "pelvis",       (0, 0.30, 0.48),       (0, 0.37, 0.47)),
    ("tail.02",         "tail.01",      (0, 0.37, 0.47),       (0, 0.44, 0.45)),
    ("tail.03",         "tail.02",      (0, 0.44, 0.45),       (0, 0.51, 0.43)),
    ("tail.04",         "tail.03",      (0, 0.51, 0.43),       (0, 0.58, 0.41)),
    ("tail.05",         "tail.04",      (0, 0.58, 0.41),       (0, 0.64, 0.39)),
    # -- eyes and eyelids (left; right is mirrored). The eye's head is the eyeball's centre. Both lids pivot on
    #    the eye's CORNER LINE, which crosses the gaze 7.7 mm ahead of the centre (base mesh v2, face_v2 Traps):
    #    turning about the corners keeps them still and the margins meet in one plane, clear of the ball.
    #    Pivoting at the centre (1b's first try) put the corners 90 deg off the gaze. Trap: the lid heads stay
    #    on the eye bone's line, under one eye radius ahead; tests/guards/base-v2.mjs fails otherwise.
    ("eye.L",           "head",         (0.035, -0.440, 0.685), (0.035, -0.465, 0.685)),
    ("eyelid.upper.L",  "head",         (0.035, -0.4477, 0.685), (0.035, -0.467, 0.697)),
    ("eyelid.lower.L",  "head",         (0.035, -0.4477, 0.685), (0.035, -0.467, 0.673)),
    # -- ear chain, root to tip (drop ear)
    ("ear.01.L",        "head",         (0.060, -0.370, 0.720), (0.085, -0.375, 0.690)),
    ("ear.02.L",        "ear.01.L",     (0.085, -0.375, 0.690), (0.095, -0.385, 0.655)),
    ("ear.03.L",        "ear.02.L",     (0.095, -0.385, 0.655), (0.100, -0.395, 0.620)),
    # -- front leg: shoulder blade, shoulder to elbow, elbow to wrist, wrist to paw, paw
    ("scapula.L",       "spine.04",     (0.070, -0.20, 0.52),  (0.085, -0.27, 0.41)),
    ("upper_arm.L",     "scapula.L",    (0.085, -0.27, 0.41),  (0.085, -0.20, 0.30)),
    ("forearm.L",       "upper_arm.L",  (0.085, -0.20, 0.30),  (0.085, -0.20, 0.12)),
    ("front_pastern.L", "forearm.L",    (0.085, -0.20, 0.12),  (0.085, -0.21, 0.04)),
    ("front_paw.L",     "front_pastern.L", (0.085, -0.21, 0.04), (0.085, -0.26, 0.01)),
    # -- hind leg: hip to stifle (knee), stifle to hock, hock to paw, paw
    ("thigh.L",         "pelvis",       (0.075, 0.24, 0.47),   (0.085, 0.17, 0.30)),
    ("shin.L",          "thigh.L",      (0.085, 0.17, 0.30),   (0.085, 0.31, 0.16)),
    ("hind_pastern.L",  "shin.L",       (0.085, 0.31, 0.16),   (0.085, 0.30, 0.04)),
    ("hind_paw.L",      "hind_pastern.L", (0.085, 0.30, 0.04), (0.085, 0.25, 0.01)),
]

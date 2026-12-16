"""Per-breed photo measurements for the all-dogs run (D-ALLDOGS-1): what muzzle_loops.PAD and face_cut.EYE_OPEN_PX
hold for the breeds after the Collie. Pure data, read by those two modules (merged into their dicts at import).
Why a module of its own: the two dicts are shared by every breed and edited by whoever builds the next one; one
file of additions keeps their diffs apart.
All px are head-front photo pixels, read by threshold (reference/measure_pad.py) or by eye on a 100 px grid.
No entry for Maltese or Greyhound (D-ALLDOGS-2): neither has a head-front photo to measure, so they get the lip loops
only (as the Dachshund) and R2 takes the default eye opening."""

# {breed: {"outline": 11 (x, y) offsets from the nose landmark, right half top to bottom, "nostril": (cx, cy, w, h)}}
PAD = {
    "chihuahua": {"outline": [(0, -24), (26, -20), (34, -12), (36, -3), (36, 6), (34, 14), (30, 21), (25, 27), (19, 31), (14, 33), (0, 34)],
                  "nostril": (15, 4, 12, 11)},
    "cocker-spaniel": {"outline": [(0, -14), (32, -10), (35, -6), (36, -2), (36, 2), (35, 7), (32, 11), (28, 15), (27, 19), (26, 23), (0, 28)],
                       "nostril": (18, 2, 8, 9)},
    "corgi": {"outline": [(0, -22), (35, -18), (40, -13), (40, -9), (40, -4), (39, 0), (38, 5), (36, 9), (32, 14), (29, 18), (0, 23)],
              "nostril": (19, 19, 8, 6)},
    "dachshund": {"outline": [(0, -21), (33, -16), (39, -10), (41, -5), (41, 1), (41, 7), (40, 12), (37, 18), (34, 23), (30, 29), (0, 35)],
                  "nostril": (22, 9, 12, 9)},
    # german-shepherd: a black nose on a black muzzle, no threshold finds it (as the boxer's): read by eye on the head-front grid
    "german-shepherd": {"outline": [(0, -38), (40, -34), (65, -22), (76, -8), (78, 8), (76, 24), (70, 40), (60, 55), (46, 68), (30, 76), (0, 80)],
                        "nostril": (38, 34, 20, 15)},
    # golden-retriever: a dark-brown nose on a golden muzzle; the threshold finds the nostrils only, the outline is read by eye
    "golden-retriever": {"outline": [(0, -60), (40, -56), (70, -42), (88, -25), (93, -5), (92, 15), (86, 35), (76, 52), (60, 68), (35, 85), (0, 95)],
                         "nostril": (44, 32, 24, 20)},
    "pomeranian": {"outline": [(0, -23), (20, -20), (28, -12), (31, -3), (31, 6), (29, 13), (25, 19), (19, 23), (13, 25), (8, 26), (0, 26)],
                   "nostril": (13, 2, 9, 8)},
    # pug: a black nose in black wrinkles, read by eye on the head-front grid (nose 690..885 across, 400..520 down)
    "pug": {"outline": [(0, -55), (45, -52), (78, -40), (95, -22), (98, -2), (95, 20), (85, 38), (68, 52), (45, 62), (22, 66), (0, 68)],
            "nostril": (45, 5, 38, 28)},
    "shih-tzu": {"outline": [(0, -20), (22, -18), (33, -10), (37, 0), (36, 10), (33, 20), (28, 28), (20, 33), (12, 35), (6, 36), (0, 36)],
                 "nostril": (16, 6, 12, 10)},
    "toy-poodle": {"outline": [(0, -28), (20, -25), (31, -16), (36, -4), (36, 6), (34, 15), (29, 23), (22, 29), (14, 32), (7, 34), (0, 35)],
                   "nostril": (14, 6, 12, 10)},
    "bernese": {"outline": [(0, -36), (26, -33), (40, -22), (46, -8), (46, 6), (44, 18), (38, 28), (30, 34), (20, 37), (10, 38), (0, 38)],
                "nostril": (20, 0, 14, 12)},
    "great-dane": {"outline": [(0, -35), (25, -33), (40, -24), (46, -10), (46, 4), (43, 16), (37, 25), (28, 31), (18, 34), (9, 35), (0, 35)],
                   "nostril": (20, 3, 14, 12)},
    # miniature-schnauzer: a black nose in a dark mask, read by eye on the head-front grid (nose 475..560 across, 325..400 down)
    "miniature-schnauzer": {"outline": [(0, -35), (24, -33), (37, -23), (42, -10), (42, 4), (40, 16), (35, 27), (27, 35), (18, 39), (9, 41), (0, 41)],
                            "nostril": (19, 10, 14, 12)},
    "shiba-inu": {"outline": [(0, -23), (28, -18), (32, -13), (33, -8), (34, -3), (34, 2), (33, 7), (31, 12), (28, 17), (25, 22), (0, 27)],
                  "nostril": (20, 2, 14, 12)},
    # yorkshire-terrier: the threshold's lower outline runs into the beard; the outline is read by eye (nose 475..550 across, 445..505 down)
    "yorkshire-terrier": {"outline": [(0, -24), (20, -21), (31, -13), (36, -3), (36, 7), (33, 17), (28, 26), (21, 32), (14, 35), (7, 36), (0, 36)],
                          "nostril": (18, 4, 10, 8)},
}
# {breed: (across, up)} the eye's lid aperture on the head-front photo
EYE_OPEN_PX = {"chihuahua": (58.0, 52.0), "cocker-spaniel": (40.0, 34.0),
                "corgi": (44.0, 38.0), "dachshund": (48.0, 40.0), "german-shepherd": (60.0, 46.0),
                "golden-retriever": (48.0, 40.0), "pomeranian": (36.0, 32.0), "pug": (130.0, 90.0), "shih-tzu": (50.0, 42.0), "toy-poodle": (44.0, 36.0), "bernese": (36.0, 28.0), "great-dane": (30.0, 22.0), "miniature-schnauzer": (38.0, 30.0), "shiba-inu": (48.0, 36.0), "yorkshire-terrier": (46.0, 38.0)}

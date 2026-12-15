"""Measure the nose pad and nostrils on a breed's head-front photo by threshold (D-MUZZLE-2), print the PAD entry
for blender/muzzle_loops.py. Needs scipy and Pillow (system python): `python measure_pad.py`.
  - nostrils: the two very dark blobs (gray < NOSTRIL_T, 2 px blur) beside the nose landmark: centre and full size.
  - pad (Labrador): the dark region (gray < PAD_T after a 3-iteration opening) that contains the landmark; its right
    outline = the row extents from the top down to the first row, past the widest, narrower than NARROW of it (below that
    the dark philtrum and lip fur drip off it). Px are offsets from the landmark (right half, top to bottom).
  - French Bulldog: grey pad on a grey muzzle (no clean threshold, a mask grows into the fur creases): its outline is
    the Labrador's scaled by the ratio of the two dogs' nostril spacings (an assumption, stated in the decision row).
"""
import json
import os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

IMAGES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
LM = {"labrador": (777, 546), "french-bulldog": (516, 394)}     # the head-front landmarks (landmarks.json)
NOSTRIL_T = {"labrador": 20, "french-bulldog": 40}
PAD_T, NARROW, WIN = 60, 0.65, 150


def gray(breed):
    return np.array(Image.open(os.path.join(IMAGES, breed, "head-front.png")).convert("L"), float)


def nostrils(breed):
    x, y = LM[breed]
    g = ndi.gaussian_filter(gray(breed), 2)[y - WIN:y + WIN, x - WIN:x + WIN]
    lab, n = ndi.label(ndi.binary_opening(g < NOSTRIL_T[breed]))
    out = []
    for k in range(1, n + 1):
        ys, xs = np.nonzero(lab == k)
        if 60 < len(xs) < 4000 and abs(ys.mean() - WIN) < 70 and 15 < abs(xs.mean() - WIN) < 100:
            out.append((xs.mean() - WIN, ys.mean() - WIN, np.ptp(xs), np.ptp(ys), len(xs)))
    out = sorted(sorted(out, key=lambda b: -b[4])[:2], key=lambda b: b[0])      # the two biggest holes
    assert len(out) == 2, out
    cx = 0.5 * (out[1][0] - out[0][0])
    return (round(cx), round(0.5 * (out[0][1] + out[1][1])), round(0.5 * (out[0][2] + out[1][2]) / 2), round(0.5 * (out[0][3] + out[1][3]) / 2))


def lab_outline():
    x, y = LM["labrador"]
    g = ndi.gaussian_filter(gray("labrador"), 3)[y - WIN:y + WIN, x - WIN:x + WIN]
    lab, _ = ndi.label(ndi.binary_opening(g < PAD_T, iterations=3))
    m = lab == lab[WIN, WIN]
    rows = {r: np.nonzero(m[r])[0] for r in range(WIN * 2) if m[r].any()}
    width = {r: np.ptp(c) for r, c in rows.items()}
    top = min(rows)
    wide = max(width.values())
    widest = max(width, key=width.get)
    bottom = next(r for r in sorted(rows) if r > widest and width[r] < NARROW * wide)
    ys = np.linspace(top, bottom, 11).astype(int)
    pts = [(0, int(top - WIN))] + [(int(rows[r].max() - WIN), int(r - WIN)) for r in ys[1:-1]] + [(0, int(bottom - WIN))]
    return pts


def main():
    out = {}
    nl, nf = nostrils("labrador"), nostrils("french-bulldog")
    o = lab_outline()
    out["labrador"] = {"outline": o, "nostril": nl}
    s = nf[0] / nl[0]
    out["french-bulldog"] = {"outline": [(round(px * s), round(nf[1] + (py - nl[1]) * s)) for px, py in o], "nostril": nf}
    print(json.dumps(out))


if __name__ == "__main__":
    main()

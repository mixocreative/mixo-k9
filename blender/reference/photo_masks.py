"""PHOTO MASKS - the dog's outline in each of a breed's photos, saved small for the photo fit to read.

Job: Blender's Python has numpy and nothing else (no OpenCV, SciPy or Pillow), so the masks the photo fit
(blender/photo_fit.py) pushes the outline toward are found here, in plain Python, once per breed:
    python blender/reference/photo_masks.py <breed-id> [--sheet out.jpg]
It writes images/<id>/masks.npz: per view a bit-packed mask at MASK_LONG pixels on the long side, and
its shape. With --sheet it draws every photo with its mask's edge (green) and its landmarks.json points
(red, named) for a person to check both before believing a fit.
Traps: views in BAD_PHOTOS (silhouette_iou.py) are left out, never fitted to. The mask is GrabCut's
(silhouette_iou.photo_mask): look at the sheet; a floor shadow or pale fur can move the edge.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from silhouette_iou import BAD_PHOTOS, PHOTOS, photo_mask  # noqa: E402

VIEWS = ("side", "front", "rear", "top", "front-34", "rear-34", "head-front", "head-34")
MASK_LONG = 512   # px on the long side: the fit works on a 1 % outline; full size only costs time and bytes


def write_masks(breed_id):
    import cv2
    out, skipped = {}, {}
    for view in VIEWS:
        path = os.path.join(PHOTOS, breed_id, view + ".png")
        if view in BAD_PHOTOS.get(breed_id, {}) or not os.path.exists(path):
            skipped[view] = BAD_PHOTOS.get(breed_id, {}).get(view, "no photo")
            continue
        mask = photo_mask(path)
        k = MASK_LONG / max(mask.shape)
        small = cv2.resize(mask.astype(np.uint8), (round(mask.shape[1] * k), round(mask.shape[0] * k)), interpolation=cv2.INTER_AREA) > 0
        out[view] = np.packbits(small)
        out[view + ".shape"] = np.array(small.shape + mask.shape)   # mask rows, cols, photo rows, cols
    np.savez_compressed(os.path.join(PHOTOS, breed_id, "masks.npz"), **out)
    print(json.dumps({"k9": "photo-masks", "breed": breed_id, "views": sorted(v for v in out if "." not in v), "skipped": skipped}))


def draw_sheet(breed_id, path):
    import cv2
    data = np.load(os.path.join(PHOTOS, breed_id, "masks.npz"))
    marks = json.load(open(os.path.join(PHOTOS, breed_id, "landmarks.json")))
    tiles = []
    for view in VIEWS:
        if view not in data:
            continue
        rows, cols, prow, pcol = data[view + ".shape"]
        mask = np.unpackbits(data[view])[:rows * cols].reshape(rows, cols)
        img = cv2.imread(os.path.join(PHOTOS, breed_id, view + ".png"))
        img = cv2.resize(img, (cols, rows), interpolation=cv2.INTER_AREA)
        edge = mask - cv2.erode(mask, np.ones((3, 3), np.uint8))
        img[edge > 0] = (0, 220, 0)
        k = cols / pcol
        for name, (x, y) in marks.get(view, {}).items():
            p = (round(x * k), round(y * k))
            cv2.circle(img, p, 4, (0, 0, 255), -1)
            cv2.putText(img, name, (p[0] + 5, p[1] - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 0, 160), 1)
        cv2.putText(img, view, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
        tile = np.full((MASK_LONG, MASK_LONG, 3), 255, np.uint8)
        tile[:rows, :cols] = img
        tiles.append(tile)
    while len(tiles) % 4:
        tiles.append(np.full_like(tiles[0], 255))
    sheet = np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)])
    cv2.imwrite(path, sheet)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--sheet" in args:
        draw_sheet(args[0], args[args.index("--sheet") + 1])
    else:
        write_masks(args[0])

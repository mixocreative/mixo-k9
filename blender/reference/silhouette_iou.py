"""Silhouette gate: how well an exported dog covers its breed's photos, as overlap (IoU) per view.

Job: one number per photo view that falls when the dog's outline leaves the photo's (a short tail, ears
too small, a head too narrow from the front). It cannot see a face; the picture sheet
(render_raw_vs_result.py) is read for that. Plain Python (numpy, scipy, Pillow, OpenCV), no Blender:
    python blender/reference/silhouette_iou.py <breed-id> [--glb path/detail.glb] [--masks OUT_DIR]
It prints one JSON line: {"breed", "iou": {view: overlap 0..1}, "skipped": {view: why}}.
With --masks it writes photo mask | dog mask | both per view, to look at.

How: the photo's dog is found by GrabCut seeded with the pixels far from the plain grey background (the
median of the border), its largest blob, holes filled (photo_mask). The dog is the exported detail.glb at rest, drawn orthographic from the
photo's side, then scaled so its outline is as TALL as the photo's (the top view: as long) and set on
the same bottom middle.
Traps:
  - The photos are Codex pictures of "the same dog", not a calibrated camera: a long lens, not truly
    orthographic, and the dog stands a little differently in each. 0.85 is a good side view, not 1.0.
  - A floor shadow darker than the grey joins the dog's blob at the paws: grey pixels darker than the
    background are taken off, so a grey or white dog on light grey may lose pixels too. Look at --masks
    before believing a low number.
  - A photo marked wrong in BAD_PHOTOS is skipped, never scored (the Labrador's front view has the tail
    between the front legs; its head-34 is a full-body view).
"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PHOTOS = os.path.join(HERE, "images")
K9_OUT = os.path.join(HERE, "..", "placeholder", "k9_out")
# view: (horizontal axis, vertical axis) of the dog's frame (X its left, -Y nose, Z up), and how it is scaled
VIEWS = {"side": ((1, 1), (2, 1), "height"), "front": ((0, 1), (2, 1), "height"), "top": ((1, 1), (0, 1), "length"),
         "head-front": ((0, 1), (2, 1), "head")}
# Photos that show something else than they should: never scored. Reason per entry.
BAD_PHOTOS = {"labrador": {"front": "the tail hangs between the front legs", "head-34": "a full-body view, not the head"},
              "french-bulldog": {"head-front": "a full-body view, crouched, not the head"},
              "dachshund": {"head-front": "a full-body view, crouched, not the head"}}


def read_glb(path):
    """(points (n, 3) in the dog's Blender frame, triangles (m, 3)) of every primitive in a .glb."""
    with open(path, "rb") as f:
        data = f.read()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    blob = data[20 + length + 8:]
    kinds = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    sizes = {"SCALAR": 1, "VEC3": 3}

    def accessor(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        n = sizes[a["type"]]
        return np.frombuffer(blob, kinds[a["componentType"]], a["count"] * n, start).reshape(-1, n)
    points, tris = [], []
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            p = accessor(prim["attributes"]["POSITION"]).astype(float)
            tris.append(accessor(prim["indices"]).reshape(-1, 3).astype(int) + sum(len(q) for q in points))
            points.append(p)
    p = np.concatenate(points)
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], axis=1), np.concatenate(tris)   # glTF is +Y up, Blender +Z up


def photo_mask(path):
    """The photo's dog: a colour threshold against the border's grey seeds OpenCV's GrabCut, which
    finds the pale fur a threshold misses (cream on light grey); then the floor shadow is taken off."""
    import cv2
    from PIL import Image
    from scipy import ndimage
    rgb = np.asarray(Image.open(path).convert("RGB"))
    small = cv2.resize(rgb, None, fx=768 / max(rgb.shape[:2]), fy=768 / max(rgb.shape[:2]), interpolation=cv2.INTER_AREA)
    f = small.astype(float)
    border = np.concatenate([f[:6].reshape(-1, 3), f[-6:].reshape(-1, 3), f[:, :6].reshape(-1, 3), f[:, -6:].reshape(-1, 3)])
    grey = np.median(border, axis=0)
    far = np.linalg.norm(f - grey, axis=2)
    chroma = f.max(2) - f.min(2)
    shadow = (f.mean(2) < grey.mean()) & (chroma < (grey.max() - grey.min()) + 8)   # darker, still grey: floor shadow
    seed = np.full(far.shape, cv2.GC_PR_BGD, np.uint8)
    seed[ndimage.binary_dilation((far > 22) & ~shadow, iterations=2)] = cv2.GC_PR_FGD
    seed[ndimage.binary_erosion((far > 45) & ~shadow, iterations=3)] = cv2.GC_FGD
    seed[:4], seed[-4:], seed[:, :4], seed[:, -4:] = cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD
    cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), seed, None, np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_MASK)
    mask = np.isin(seed, (cv2.GC_FGD, cv2.GC_PR_FGD)) & ~(shadow & (far < 60))
    mask = ndimage.binary_opening(mask, iterations=1)
    labels, count = ndimage.label(mask)
    if count:
        mask = labels == 1 + np.argmax(ndimage.sum(mask, labels, range(1, count + 1)))
    mask = ndimage.binary_fill_holes(ndimage.binary_closing(mask, iterations=2))
    return cv2.resize(mask.astype(np.uint8), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST).astype(bool)


def dog_mask(points, tris, view, shape, photo):
    """The dog drawn into an image of `shape`, scaled and placed onto the photo mask's outline."""
    from PIL import Image, ImageDraw
    (hu, su), (hv, sv), how = VIEWS[view]
    u, v = su * points[:, hu], -sv * points[:, hv]          # image rows grow downwards
    rows, cols = np.nonzero(photo)
    top, bottom, left, right = rows.min(), rows.max(), cols.min(), cols.max()
    if how == "length":
        scale = (right - left) / np.ptp(u)
    elif how == "head":                                         # a close-up: as wide as the photo's head a third of the way down
        at = top + (bottom - top) // 3
        band = points[:, 2] > points[:, 2].max() - (np.ptp(v) * 0.25)
        scale = (np.ptp(np.nonzero(photo[at])[0])) / max(np.ptp(u[band]), 1e-9)
    else:
        scale = (bottom - top) / np.ptp(v)
    x = (u - (u.max() + u.min()) / 2) * scale + (left + right) / 2
    y = (v - (v.max() if how != "head" else v.min())) * scale + (bottom if how != "head" else top)
    if how == "head":
        y = (v - v.min()) * scale + top
    image = Image.new("1", (shape[1], shape[0]), 0)
    draw = ImageDraw.Draw(image)
    for t in tris:
        draw.polygon([(x[i], y[i]) for i in t], fill=1)
    return np.asarray(image, dtype=bool)


def score(breed_id, glb=None, masks=None):
    points, tris = read_glb(glb or os.path.join(K9_OUT, breed_id, "detail.glb"))
    out = {"breed": breed_id, "iou": {}, "skipped": {}}
    for view in VIEWS:
        path = os.path.join(PHOTOS, breed_id, f"{view}.png")
        if view in BAD_PHOTOS.get(breed_id, {}):
            out["skipped"][view] = BAD_PHOTOS[breed_id][view]
            continue
        if not os.path.exists(path):
            out["skipped"][view] = "no photo yet"
            continue
        photo = photo_mask(path)
        dog = dog_mask(points, tris, view, photo.shape, photo)
        out["iou"][view] = round(float((photo & dog).sum() / max((photo | dog).sum(), 1)), 3)
        if masks:
            from PIL import Image
            os.makedirs(masks, exist_ok=True)
            both = np.stack([photo, dog, np.zeros_like(dog)], axis=2).astype(np.uint8) * 255
            Image.fromarray(both).save(os.path.join(masks, f"{breed_id}_{view}.png"))
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    value = lambda flag: args[args.index(flag) + 1] if flag in args else None
    print(json.dumps(score(args[0], value("--glb"), value("--masks"))))

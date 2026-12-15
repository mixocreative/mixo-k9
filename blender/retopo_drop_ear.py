"""RETOPO DROP EAR - plan step R1 for a breed whose ears hang (Labrador; D-HEAD-RETOPO, D-EAR-5): finds each
hanging ear on the target from the side and lays out the ear piece's outer face on it. retopo_head.py owns
the rest of the ear (its back, the sunk root ring, the fit) through retopo_head.ear_sheet, the same as a bat ear.

  find(target, c, n)  -> per side the side depth map and the ear in it; the target's ear vertices, the ear's
                         outer-face vertices (the ear gate's target) and the target with its ears laid flat on
                         the map's skull (what the head is fitted to near the ears).
  front_grid(found)   -> the left ear's outer face (rows, cols, 3) from its root line down to the tip, and each
                         point's share of the way down (retopo_v2.bat_ear_grid's `above`).

Why from the side and not from tags: set_target.py's ear tag finds only what stands above the crown (an upright
ear); a drop ear hangs below it. Hunyuan fuses the upper half of a drop ear onto the cheek (one skin), and only
its lower half hangs free (a ray from the side goes in, out and in again): retopo_v2.drop_ear_mask fills a
skull under the fused part and calls ear what stands RISE mm off it.
Traps:
  - The depth map is cut at the neck plane: past it the target is the side run's (mv_head_target.py), whose ear
    is elsewhere. A ring further back (--neck) keeps the whole ear ahead of it (Labrador: 372, not 396).
  - Hunyuan's free flap is thick (5-24 mm) and stands 4-32 mm off the cheek: only its OUTER face is the ear's
    shape; the ear piece is a sheet behind it, its wall the print rule's (D-EAR-4 reversed), grown outward from the cheek side.
"""
import os
import sys

import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ear_shape as es  # noqa: E402  (pure numpy: an ear's outline profile in a mask)
import retopo_v2 as rv  # noqa: E402

STEP = 2.0                 # mm per side-map cell
GROW = 50.0                # mm: the free flap grown by this before the first skull membrane (drop_ear_mask's trap)
RISE = 3.0                 # mm off the skull that is ear
ROOT_SHARE = 0.08          # the root line this share of the ear's length below its top (drop_ear_frame)
ARCH = 0.3                 # the tip ring's ends this share higher than its middle: a round hanging tip
TOP = 0.97                 # the tip ring's middle, share of the length (the pinched end rounds past it)
CURL = 0.5                 # an edge lies at most this x its row's half width x u^2 inside the middle (no keel)
LEN_X = 1.15               # the photo's ear hangs to the jaw line; Hunyuan's mask is a flap shorter than that
WID_X = 1.5                # ...and broad (width ~ 0.35 x length, the mask's ~0.2); grows OUTWARD, root line unmoved
FIT = (2, 3)               # degree across, down of the outer face's smoothing surface (retopo_v2.fit_grid)


def side_map(tree, sign, ys, zs, reach):
    """(rows z, cols y, 3) |x| of the first three skin crossings a ray from the dog's `sign` side meets on that
    side of the middle (nan past the last)."""
    out = np.full((len(zs), len(ys), 3), np.nan)
    d = Vector((-sign, 0.0, 0.0))
    for i, z in enumerate(zs):
        for j, y in enumerate(ys):
            o = Vector((sign * reach, y, z))
            for k in range(3):
                hit = tree.ray_cast(o, d, 2 * reach)
                if hit[0] is None or sign * hit[0].x <= 0:
                    break
                out[i, j, k] = sign * hit[0].x
                o = hit[0] + d * 1e-3
    return out


def find(points, tree, c, n):
    """Each side's hanging ear on the target (`points`, `tree` its head skin incl. the ears, the neck plane c, n).
    Returns ({side: {mask, skull, outer, ys, zs}}, {side: ear vertex mask}, {side: outer-face vertex mask},
    the points with every ear vertex moved straight in onto the map's skull: the skull the head is fitted to)."""
    ahead = (points - c) @ n > 0
    head = points[ahead]
    ys = np.arange(head[:, 1].min() - STEP, head[:, 1].max() + STEP, STEP)
    zs = np.arange(head[:, 2].min() - STEP, head[:, 2].max() + STEP, STEP)
    reach = float(np.abs(head[:, 0]).max() + 20.0)
    yy, zz = np.meshgrid(ys, zs)
    plane = (yy - c[1]) * n[1] + (zz - c[2]) * n[2] > 0          # n has no x part: the ring is mirrored
    maps, ear, face, laid = {}, {}, {}, np.array(points, float)
    for side, sign in (("L", 1.0), ("R", -1.0)):
        layers = side_map(tree, sign, ys, zs, reach)
        hits = np.sum(~np.isnan(layers), 2)
        valid = (hits > 0) & plane
        free = valid & (hits >= 3)                                # in, out, in again: a flap off the cheek
        mask, skull = rv.drop_ear_mask(np.nan_to_num(layers[..., 0]), np.nan_to_num(layers[..., 2]), valid, free,
                                       grow=int(GROW / STEP), rise=RISE)
        if not mask.any():
            raise SystemExit(f"retopo_drop_ear: no hanging ear found on side {side} (no flap off the cheek)")
        maps[side] = {"mask": mask, "skull": skull, "outer": np.nan_to_num(layers[..., 0]), "ys": ys, "zs": zs, "free": free}
        i = np.clip(np.round((points[:, 2] - zs[0]) / STEP).astype(int), 0, len(zs) - 1)
        j = np.clip(np.round((points[:, 1] - ys[0]) / STEP).astype(int), 0, len(ys) - 1)
        off = sign * points[:, 0]
        ear[side] = ahead & (off > 0) & mask[i, j] & (off > skull[i, j] + RISE / 2)
        face[side] = ear[side] & (np.abs(off - maps[side]["outer"][i, j]) < 1.5)
        laid[ear[side], 0] = sign * skull[i, j][ear[side]]
    return maps, ear, face, laid


def front_grid(found, tree, rows, cols, heights):
    """The LEFT ear's outer face as (rows, cols, 3) points, ring 0 on the root line, the last at the hanging tip,
    columns front (nose side) to back; and (rows, cols) each point's share of the way down. The outline is the
    side mask's (ear_shape.ear_profile, as a photo's ear: root line, axis to the tip, half widths per height),
    the grid retopo_v2.bat_ear_grid's (an arched end: here the round tip); x is the target's outer face straight
    out from the side, evened as one smooth surface (Hunyuan's ear face carries lumps and the fold's crease)."""
    m, ys, zs = found["mask"], found["ys"], found["zs"]
    tip, front, back = rv.drop_ear_frame(m, ROOT_SHARE)
    base, axis, across, length, centres, halves = es.ear_profile(m, tip, front, back, heights)
    share = lambda p: np.array([(p - base) @ across, (p - base) @ axis]) / length
    grid, above = rv.bat_ear_grid(rows, cols, heights, (centres + (WID_X - 1) * halves) / length,
                                  halves * WID_X / length, share(front), share(back), TOP, ARCH)
    grid[..., 1] *= LEN_X                                    # longer, same rows: the root line (share ~0) stays put
    cells = base + length * (grid[..., :1] * across + grid[..., 1:] * axis)          # (col, row) + 0.5
    y, z = ys[0] + (cells[..., 0] - 0.5) * STEP, zs[0] + (cells[..., 1] - 0.5) * STEP
    reach = float(found["outer"].max() + 20.0)
    x, seen = np.zeros(y.shape), np.zeros(y.shape, bool)
    for r, k in np.ndindex(y.shape):
        hit = tree.ray_cast(Vector((reach, y[r, k], z[r, k])), Vector((-1.0, 0.0, 0.0)), 2 * reach)
        if hit[0] is not None and hit[0].x > 0:
            x[r, k], seen[r, k] = hit[0].x, True
    x = rv.fit_grid(rv.fill_grid(x, seen), np.ones(x.shape, bool), *FIT)
    # Trap: near the tip the rows are narrow, and the rays at the edges met the cheek under the free flap (30 mm
    # in from the middle's): the bowed row stood out as a keel with a point at the tip. The rim curls toward
    # the cheek, but no steeper than CURL across the row's half width.
    half = np.linalg.norm(np.stack([y[:, -1] - y[:, 0], z[:, -1] - z[:, 0]], -1), axis=-1) / 2
    u = np.linspace(-1.0, 1.0, x.shape[1])
    x = np.maximum(x, x[:, [x.shape[1] // 2]] - CURL * half[:, None] * u ** 2)
    return np.stack([x, y, z], -1), above

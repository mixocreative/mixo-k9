"""SOCKET EAR - a breed head that carries the base's ear SOCKET and wears a catalogue ear on it (D-HEAD-EARS,
D-SOCKET-1, D-PARTS-3). numpy only (parts_v2 is numpy only too); retopo_head.py does the Blender side.

Why: building an ear per breed from the raw target failed on the beagle, boxer and border collie (D-HEAD-BREEDS:
flat slabs, 96-182 ear crossings). The head instead holds a 12-vertex socket ring (a hole in the cage, 2 x 4 box
cells on the skull side) and the ear is the catalogue part (`blender/base_v2/parts_v2.build_part`, the same
cage the catalogue's GLB is the subdivision of), seated the way the app seats a part (`src/engine/parts/
fitPart.ts`, `socketRing.ts`):
  - scaled uniformly by (the breed's ear length) / (the part's own), about the ring's middle;
  - its root ring IS the head's ring, slot for slot (the app copies the posed ring onto the part's rim);
  - the right ear is the left's mirror, its winding turned over, joined to the ring that is the left ring's mirror.
Traps:
  - The ring order is D-SOCKET-1's: slot 0 the front-top corner, slots 0-4 down the FRONT edge, 4-6 the bottom,
    6-10 up the back, 10-0 forward along the top (counter-clockwise from outside the left ear). parts_v2 builds its
    rings from that order; a ring that starts elsewhere seats a twisted ear. `order_ring` takes it from geometry.
  - The part is built at the catalogue's size on a ring shrunk 1/s about its middle and scaled up again afterwards:
    parts_v2's path, thickness, lift and hug gap are all in mm and scale with it, with no change to parts_v2.
  - The flap is laid on the head's own skin (parts_v2.HUG), the way make_dog_v2 lays a part on its breed: the
    catalogue GLB's hug is the BASE head's, and on a narrower head the flap would stand off or go through.
    `python blender/socket_ear.py` runs the selftest.
"""
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "base_v2"))
import parts_v2 as pv  # noqa: E402

SUMMARY = json.load(open(os.path.join(HERE, "base_v2", "base_v2.summary.json"), encoding="utf-8"))
BASE_RING = np.array(SUMMARY["sockets"]["ear.L"]["ring"], float)     # the base's left ear ring, mm: the catalogue's seat
PATCH = (2, 4)                     # the socket patch in box cells: along y (front to back) x down z (D-SOCKET-1: 4 x 2)
RING = 12


def order_ring(loop, pts):
    """The patch's rim `loop` (ids, a closed walk) in D-SOCKET-1 order for the LEFT ear: slot 0 the front-top corner,
    then down the front edge. Input: ids and their points (a patch on the skull's +X side: front = smaller y).
    Output: the ids in slot order. Raises if the rim is not 12 vertices or its start is not a clear corner."""
    loop = np.asarray(loop)
    if len(loop) != RING:
        raise ValueError(f"order_ring: the socket rim has {len(loop)} vertices, not {RING}")
    p = pts[loop]
    # the corner: highest, then furthest forward (the patch is a box face's block, so its rows are level)
    start = int(np.lexsort((p[:, 1], -np.round(p[:, 2], 3)))[0])
    # the long front edge runs DOWN from slot 0 (4 edges), the short top edge runs back (2 edges): take the way that falls furthest
    walks = [np.concatenate([[loop[start]], loop[(start + step * np.arange(1, RING)) % RING]]) for step in (1, -1)]
    return max(walks, key=lambda w: pts[w[0], 2] - pts[w[4], 2])


def photo_similarity(photo_a, photo_b, model_a, model_b):
    """The side view's map from photo pixels (x right, y down) to model (y, z) mm: the 2-D similarity that takes
    two photo landmarks (nose, eye) to the same two on the model. Returns (function, scale mm per px, turn deg).
    Why a similarity and not the solved camera: R1 has no cameras yet (photo_sheet makes them from R1), and the
    side view is orthographic to the dog's middle plane. The turn says how far the photo's head is tilted from the model's."""
    pa, pb = np.asarray(photo_a, float), np.asarray(photo_b, float)
    ma, mb = np.asarray(model_a, float), np.asarray(model_b, float)
    flip = lambda v: np.array([v[0], -v[1]])                     # photo y runs down, model z runs up
    va, vb = flip(pb - pa), mb - ma
    scale = np.linalg.norm(vb) / np.linalg.norm(va)
    turn = np.arctan2(vb[1], vb[0]) - np.arctan2(va[1], va[0])
    rot = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
    return (lambda p: ma + scale * rot @ flip(np.asarray(p, float) - pa)), float(scale), float(np.degrees(turn))


def seat_ear(part_id, ring, skin, length_mm, hug=None, fit=None):
    """The LEFT catalogue ear on a head's socket ring. Input: the part id, the head's ring (12, 3) in slot order, the
    head's skin (points, normals) at rest (None: the catalogue path, no hug), the breed's ear length (top of the ring to the tip, mm), `hug` an optional
    (first key, gap mm) override of parts_v2.HUG, `fit` an optional (lift, out) override of parts_v2.PART_FIT (where the flap's path starts: mm down the socket, mm off the skin; catalogue size). Output: (verts (m, 3), quads with ring slots as -(slot + 1),
    the scale used). The caller resolves the slots to its ring's ids."""
    ring = np.asarray(ring, float)
    own = pv.build_part(part_id, BASE_RING)                          # the catalogue's own length, base ring to tip
    top = float(BASE_RING[:, 2].max())
    # reach from the ring's top, either way: a hanging ear's tip is below it, an upright ear's above (a signed length gave the erect ear scale < 0)
    scale = length_mm / float(np.abs(own["verts"][:, 2] - top).max())
    c = ring.mean(axis=0)
    shrunk = lambda p: c + (np.asarray(p, float) - c) / scale
    part = pv.build_part(part_id, shrunk(ring), skin=None if skin is None else (shrunk(skin[0]), skin[1]), hug=hug, fit=fit)
    return c + scale * (part["verts"] - c), part["quads"], float(scale)


def mirror_ear(verts, quads):
    """The right ear from the left's: x negated, every quad turned over (slot ids unchanged: ear.R's slot i is ear.L's mirror)."""
    return verts * (-1, 1, 1), [q[::-1] for q in quads]


def selftest():
    # order_ring: the base's own ring, started and walked any way, comes back in slot order
    ring = BASE_RING
    for shift in range(RING):
        for step in (1, -1):
            loop = (shift + step * np.arange(RING)) % RING
            got = order_ring(loop, ring)
            assert (got == np.arange(RING)).all(), (shift, step, got)
    # photo_similarity: a pure scale and shift when the two landmark pairs are parallel
    f, s, t = photo_similarity((0, 0), (100, 0), (10, 5), (60, 5))
    assert abs(s - 0.5) < 1e-9 and abs(t) < 1e-9 and np.allclose(f((0, 100)), (10, -45))
    # seat_ear at the base's own size on the base's own ring is parts_v2's part, unscaled
    v, q, sc = seat_ear("ear-drop", ring, None, float(np.abs(pv.build_part("ear-drop", ring)["verts"][:, 2] - ring[:, 2].max()).max()))
    assert abs(sc - 1) < 1e-9 and len(q) == 56
    # mirrored: slot ids kept, turn reversed
    mv, mq = mirror_ear(v, q)
    assert np.allclose(mv[:, 0], -v[:, 0]) and mq[0] == q[0][::-1]
    print("socket_ear selftest ok")


if __name__ == "__main__":
    selftest()

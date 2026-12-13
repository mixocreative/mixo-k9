"""
EAR AND TAIL PART SHAPES - the measurements and pure geometry of the swappable parts (D-PARTS-1).
numpy only, no bpy: make_parts.py turns what this returns into Blender meshes, GLBs and renders.
Self-check without Blender: python part_shapes.py

Frame, as the K9 panel: metres, Z up, nose to -Y, left = +X. Every part is typed RELATIVE TO ITS
CHAIN ROOT (the head of ear.01.L or of tail.01 in the master rig) and sized for the master rig, a
0.57 m dog. Ears are the LEFT ear; the right one is this mirrored in X, never typed.

How a part is made: sweep() lofts one closed tube through a row of keys, root to tip. A key is
  K(position, half width, half thickness, face, cup, under, blade)
"face" is the way the inner side of the leather (or the top of the tail) looks; the width runs
across it. A fold (rose, button) is the path turning while `face` turns with it.

What sweep() returns is a SEED CAGE, not the solid: a low-poly, all-quad mesh (a ring of 8 or 12
points per loop, a loop every centimetre or two, four- or six-quad caps) that a person can edit by
hand. `make_parts.py --seed` puts it in parts.blend once, with a Subdivision Surface modifier
(level 2). From then on THE CAGE IN parts.blend IS THE PART: a person edits it there, and the
export reads it there. Trap: changing a number in this file changes nothing that ships until that
part is seeded again with --force, which throws away any hand edit of its cage.
Trap: subdivision pulls a surface INSIDE its cage, so every section is typed at its finished size
and sweep() fattens the cage ring to make up for it. Thickness is therefore measured on the
subdivided solid, in make_parts.py, never on the cage.

The first key of every part is the COLLAR: it sits behind the root, inside the skull or the rump,
and is as fat as the root. It is what a union overlaps, so no gap opens on a breed whose head or
croup is a little smaller than the master's. Nothing of it is meant to be seen.

Thickness: a print 100 mm tall of the 0.727 m draft Labrador is 1:7.3, so the 1.2 mm a printer
needs is 8.7 mm here. A part is scaled by the breed's chain length (the Labrador's tail chain is
0.83 of the master's), so parts are typed fatter than that. Real ear leather is 3-4 mm; these are
print ears.

Known rough edges (drafts, not sculpts):
  - an ear is one sheet of leather: no inner ear, no tragus, no hair tufts;
  - the plume's feathering is one blade with a wavy edge, not locks of hair;
  - a fold is a smooth bend of the sheet; the crease of a real button ear is sharper.
"""

import numpy as np

BLADE = 0.013                               # half thickness of the plume's feather blade, at the cage
QUADS = (100, 600)                          # a cage a person can edit: no fewer, no more


def K(pos, a, b, face=(0, 0, 1), cup=0.0, under=None, blade=0.0):
    """One key: half width a, half thickness b on the face side and `under` on the other."""
    return (*pos, a, b, b if under is None else under, *face, cup, blade)


def chain_weights(t, bones):
    """(n, bones) skin weights for a place t in 0..1 along the chain: a hat per bone, centred on
    the bone's middle, so a vertex has at most two bones and the weights sum to 1."""
    x = np.clip(np.asarray(t)[:, None] * bones, 0.5, bones - 0.5)
    return np.clip(1 - np.abs(x - (np.arange(bones) + 0.5)), 0, 1)


def sweep(keys, chain_length, length=None, loops=14, ring=8, n=6.0):
    """Keys -> (cage verts, cage quads, t).
    n: how square the section is. 2 is an ellipse (tails). Ears take 6, a rounded slab: an ellipse
       of leather thins all the way to its rim, and most of the sheet would be under print thickness.
    t: per cage vertex, how far along the chain it sits (0 root .. 1 tip), what the skin weights
       read. A part longer than the chain is spread over the whole chain; a shorter one (bob) stays
       on the first bones, so a far tail bone never swings a stub about a pivot it is nowhere near.
    length: the root-to-tip length as a share of the chain; None keeps the typed positions.
    Trap: `length` scales positions only. Scaling the section with it would thin the leather."""
    keys = np.array(keys, dtype=float)
    chord = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(keys[:, :3], axis=0), axis=1))])
    s = np.linspace(0, chord[-1], loops)
    rows = np.column_stack([np.interp(s, chord, keys[:, i]) for i in range(keys.shape[1])])
    root = int(np.argmin(np.abs(s - chord[1])))          # keys[0] is the collar, keys[1] the root
    p = rows[:, :3] - rows[root, :3]
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    if length:
        p *= length * chain_length / (arc[-1] - arc[root])
        arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    arc -= arc[root]
    grow = 6 / (4 + 2 * np.cos(2 * np.pi / ring))        # undoes the subdivision: a ring of 8 keeps 0.90 of its radius
    a, top, under, cup, blade = rows[:, 3] * grow, rows[:, 4] * grow, rows[:, 5] * grow, rows[:, 9], rows[:, 10]

    under = under * np.where(blade > 1e-6, 1 + 0.12 * (-1.0) ** np.arange(loops), 1)   # locks: every other loop of a blade hangs lower
    tangent = np.gradient(p, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    wide = np.cross(tangent, rows[:, 6:9])
    wide /= np.linalg.norm(wide, axis=1, keepdims=True)
    face = np.cross(wide, tangent)

    theta = np.linspace(0, 2 * np.pi, ring, endpoint=False)
    c, sn = np.cos(theta)[None, :], np.sin(theta)[None, :]
    x = a[:, None] * np.sign(c) * np.abs(c) ** (2 / n)
    z = np.where(sn >= 0, top[:, None], under[:, None]) * np.sign(sn) * np.abs(sn) ** (2 / n)
    # The feather blade: under the core the section narrows to a slab with a round edge, instead of
    # closing like an ellipse (which would end in a knife edge no printer keeps).
    bx = np.sign(c) * np.sqrt(np.abs(c)) * (blade[:, None] + (a - blade)[:, None] * (1 - np.abs(sn)) ** 2)
    feathered = (blade[:, None] > 1e-6) & (sn < 0)
    x, z = np.where(feathered, bx, x), np.where(feathered, -under[:, None] * np.abs(sn), z)
    z = z + cup[:, None] * x * x / a[:, None]             # cup > 0 curls the edges toward `face`

    rings = p[:, None, :] + x[:, :, None] * wide[:, None, :] + z[:, :, None] * face[:, None, :]
    reach = min(a[-1], (top[-1] + under[-1]) / 2)         # the tip cap's middle stands proud, so the tip rounds
    verts = np.concatenate([rings.reshape(-1, 3), [rings[0].mean(axis=0)], [rings[-1].mean(axis=0) + tangent[-1] * reach]])
    faces = [[r * ring + i, r * ring + (i + 1) % ring, (r + 1) * ring + (i + 1) % ring, (r + 1) * ring + i]
             for r in range(loops - 1) for i in range(ring)]
    first, last, end = loops * ring, loops * ring + 1, (loops - 1) * ring
    # Caps in quads, two ring edges each, round a middle vertex: a fan of triangles would pinch.
    faces += [[first, (i + 2) % ring, i + 1, i] for i in range(0, ring, 2)]
    faces += [[last, end + i, end + i + 1, end + (i + 2) % ring] for i in range(0, ring, 2)]

    part_length = arc[-1] + reach
    station_t = np.clip(arc / max(part_length, chain_length), 0, 1)
    t = np.concatenate([np.repeat(station_t, ring), [0.0, station_t[-1]]])
    return verts, faces, t


# ----------------------------------------------------------------------------------------
# Ears. Root = head of ear.01.L, on the side of the skull top. x out, -y forward, z up.
# ----------------------------------------------------------------------------------------
_FRONT = (0.47, -0.88, 0.0)       # an erect ear opens forward and a little outward
_IN = (-1, 0, 0)                  # a hanging ear's inner side lies against the cheek

EARS = {
    "ear-erect": dict(
        title="Erect ears", names={"zh-Hant": "立耳", "ja": "立ち耳"}, like="German Shepherd, Husky", length=1.0,
        keys=[K((-0.012, -0.004, -0.024), 0.036, 0.016, _FRONT, 0.10),
              K((0.000, 0.000, 0.000), 0.038, 0.014, _FRONT, 0.30),
              K((0.004, -0.003, 0.030), 0.036, 0.009, _FRONT, 0.50),
              K((0.009, -0.006, 0.062), 0.028, 0.0065, _FRONT, 0.50),
              K((0.013, -0.009, 0.090), 0.017, 0.0068, _FRONT, 0.35),
              K((0.016, -0.011, 0.110), 0.008, 0.0065, _FRONT, 0.20)]),
    # Hanging ears lie ON the cheek: 20 mm out from the root is half sunk into a Labrador's cheek, so
    # the union has a clear step to cut and no paper-thin gap behind the leather. Trap: an ear whose
    # outer side is level with the skin gives a ragged, near-coplanar union.
    "ear-drop": dict(
        title="Drop ears", names={"zh-Hant": "垂耳", "ja": "垂れ耳"}, like="Labrador, hounds", length=1.0,
        keys=[K((-0.016, 0.002, 0.004), 0.024, 0.012, (0.3, 0, -1)),
              K((0.000, 0.000, 0.000), 0.027, 0.010, (-0.2, 0, -1)),
              K((0.012, -0.002, -0.005), 0.033, 0.008, (-0.6, 0, -0.8), 0.05),   # the fold over the top
              K((0.019, -0.006, -0.022), 0.038, 0.0065, (-1, 0, -0.2), 0.10),
              K((0.021, -0.011, -0.048), 0.038, 0.0068, _IN, 0.10),
              K((0.021, -0.017, -0.078), 0.030, 0.0065, _IN, 0.08),
              K((0.020, -0.022, -0.102), 0.017, 0.0065, _IN, 0.04),
              K((0.019, -0.024, -0.113), 0.008, 0.0065, _IN)]),
    "ear-rose": dict(
        title="Rose ears", names={"zh-Hant": "玫瑰耳", "ja": "ローズ耳"}, like="Greyhound, Whippet, Pit Bull", length=0.85,
        keys=[K((-0.008, 0.000, -0.018), 0.022, 0.013, (0.6, -0.8, 0)),
              K((0.000, 0.000, 0.000), 0.023, 0.011, (0.6, -0.8, 0), 0.30),
              K((0.006, 0.005, 0.015), 0.024, 0.008, (0.7, -0.7, 0.1), 0.45),
              K((0.012, 0.018, 0.022), 0.023, 0.0065, (0.85, -0.4, 0.3), 0.50),  # folds back, burr showing
              K((0.017, 0.038, 0.016), 0.021, 0.0068, (0.9, -0.2, 0.35), 0.45),
              K((0.020, 0.058, 0.000), 0.015, 0.0065, (0.9, -0.15, 0.35), 0.30),
              K((0.021, 0.072, -0.016), 0.007, 0.0065, (0.9, -0.1, 0.35), 0.10)]),
    "ear-button": dict(
        title="Button ears", names={"zh-Hant": "鈕扣耳", "ja": "ボタン耳"}, like="Jack Russell, Fox Terrier, Pug", length=0.85,
        keys=[K((-0.008, 0.006, -0.022), 0.024, 0.014, (0.4, -0.9, 0)),
              K((0.000, 0.000, 0.000), 0.024, 0.012, (0.4, -0.9, 0), 0.20),
              K((0.004, -0.003, 0.020), 0.025, 0.009, (0.4, -0.9, -0.1), 0.25),
              K((0.008, -0.011, 0.034), 0.026, 0.007, (0.3, -0.5, -0.8), 0.15),
              K((0.012, -0.026, 0.038), 0.025, 0.006, (0, 0.1, -1), 0.10),       # the fold: flap tips forward
              K((0.016, -0.042, 0.028), 0.022, 0.0068, (-0.1, 0.6, -0.8), 0.10),
              K((0.019, -0.055, 0.011), 0.015, 0.0065, (-0.15, 0.75, -0.65), 0.05),
              K((0.021, -0.064, -0.004), 0.007, 0.0065, (-0.15, 0.8, -0.6))]),
    "ear-pendant": dict(
        title="Long pendant ears", names={"zh-Hant": "長垂耳", "ja": "長い垂れ耳"}, like="Cocker Spaniel, Beagle, Basset", length=1.55, loops=16,
        keys=[K((-0.016, 0.002, 0.008), 0.024, 0.012, (0.3, 0, -1)),
              K((0.000, 0.000, 0.000), 0.027, 0.010, (-0.3, 0, -1)),
              K((0.011, 0.000, -0.008), 0.033, 0.008, (-0.7, 0, -0.7), 0.05),
              K((0.018, -0.004, -0.036), 0.041, 0.0065, _IN, 0.10),
              K((0.020, -0.010, -0.082), 0.047, 0.0068, _IN, 0.10),
              K((0.020, -0.016, -0.126), 0.047, 0.0068, _IN, 0.08),
              K((0.019, -0.020, -0.158), 0.036, 0.0065, _IN, 0.04),
              K((0.018, -0.022, -0.176), 0.018, 0.0065, _IN)]),
}


# ----------------------------------------------------------------------------------------
# Tails. Root = head of tail.01, where the croup ends. +y is behind the dog, z up.
# `face` is the tail's top (dorsal) side; `under` is where the longer hair hangs.
# ----------------------------------------------------------------------------------------
_COLLAR = (0, -0.060, 0.012)      # ahead of the root, along the pelvis bone, inside the rump


def _curl():
    """A spitz tail: up from the root and over the back in a shrinking spiral, leaning to the
    left so the tip lies beside the root of the curl instead of touching it."""
    keys = [K(_COLLAR, 0.050, 0.048)]
    for f in np.linspace(0, 1, 13):
        angle = np.radians(-90 + 300 * f)
        r = 0.135 - 0.050 * f
        fat = 0.044 + 0.010 * np.sin(np.pi * min(1, f * 1.4)) - 0.030 * max(0, f - 0.6) / 0.4
        pos = (0.045 * f * f, r * np.cos(angle), 0.135 + r * np.sin(angle))
        keys.append(K(pos, fat, fat * 0.9, (0, -np.cos(angle), -np.sin(angle)), under=fat * 1.4))
    return keys


TAILS = {
    "tail-otter": dict(
        title="Otter tail", names={"zh-Hant": "水獺尾", "ja": "オッターテール"}, like="Labrador", length=1.0, n=2.0,
        keys=[K(_COLLAR, 0.064, 0.064), K((0, 0.00, 0.00), 0.060, 0.060), K((0, 0.07, -0.010), 0.056, 0.056),
              K((0, 0.14, -0.030), 0.050, 0.050), K((0, 0.21, -0.050), 0.041, 0.041),
              K((0, 0.28, -0.070), 0.029, 0.029), K((0, 0.34, -0.090), 0.015, 0.015)]),
    "tail-saber": dict(
        title="Saber tail", names={"zh-Hant": "軍刀尾", "ja": "サーベル尾"}, like="German Shepherd", length=1.3, n=2.0, loops=16,
        keys=[K(_COLLAR, 0.050, 0.050), K((0, 0.000, 0.000), 0.046, 0.044, (0, 0.45, 0.9), under=0.048),
              K((0, 0.050, -0.025), 0.045, 0.042, (0, 0.7, 0.7), under=0.056),
              K((0, 0.090, -0.090), 0.045, 0.040, (0, 1, 0.3), under=0.068),
              K((0, 0.110, -0.170), 0.043, 0.038, (0, 1, 0.1), under=0.072),
              K((0, 0.120, -0.260), 0.038, 0.032, (0, 1, 0.1), under=0.062),
              K((0, 0.145, -0.330), 0.028, 0.024, (0, 1, 0.4), under=0.042),
              K((0, 0.185, -0.385), 0.014, 0.012, (0, 0.8, 0.7), under=0.016)]),
    "tail-curled": dict(title="Curled tail", names={"zh-Hant": "捲尾", "ja": "巻き尾"}, like="Spitz, Shiba, Pug", length=None, n=2.0, loops=22, keys=_curl()),
    "tail-plume": dict(
        title="Plume tail", names={"zh-Hant": "羽狀尾", "ja": "飾り尾"}, like="Golden Retriever, Australian Shepherd", length=1.15, n=2.0,
        loops=16, ring=12,
        keys=[K(_COLLAR, 0.050, 0.050, under=0.050, blade=BLADE),
              K((0, 0.000, 0.000), 0.044, 0.044, under=0.052, blade=BLADE),
              K((0, 0.070, 0.004), 0.038, 0.036, under=0.090, blade=BLADE),
              K((0, 0.150, 0.014), 0.030, 0.028, under=0.120, blade=BLADE),
              K((0, 0.230, 0.032), 0.022, 0.020, under=0.112, blade=BLADE),
              K((0, 0.295, 0.054), 0.015, 0.014, under=0.078, blade=BLADE),
              K((0, 0.340, 0.074), 0.010, 0.010, under=0.040, blade=BLADE),
              K((0, 0.368, 0.090), 0.0075, 0.0075, under=0.012, blade=BLADE)]),
    "tail-bob": dict(
        title="Bob tail", names={"zh-Hant": "短尾", "ja": "ボブテール"}, like="Corgi, French Bulldog", length=None, n=2.0, loops=13,
        keys=[K(_COLLAR, 0.056, 0.056), K((0, 0.000, 0.000), 0.050, 0.050), K((0, 0.040, 0.008), 0.045, 0.045),
              K((0, 0.072, 0.020), 0.036, 0.036), K((0, 0.094, 0.032), 0.023, 0.023)]),
}

# `names` carries zh-Hant and ja; the English name is `title`. make_parts.py writes all three into the item.
PARTS = {**{i: {"kind": "ear", **p} for i, p in EARS.items()}, **{i: {"kind": "tail", **p} for i, p in TAILS.items()}}
_SWEEP_ARGS = ("length", "loops", "ring", "n")


def build(part_id, chain_length):
    """A part's seed cage in its root's frame: (verts, quads, t)."""
    spec = PARTS[part_id]
    return sweep(spec["keys"], chain_length, **{k: spec[k] for k in _SWEEP_ARGS if k in spec})


if __name__ == "__main__":   # python part_shapes.py
    for part_id, spec in PARTS.items():
        verts, faces, t = build(part_id, 0.114 if spec["kind"] == "ear" else 0.352)
        edges = {}
        for face in faces:
            for a, b in zip(face, face[1:] + face[:1]):
                edges[(min(a, b), max(a, b))] = edges.get((min(a, b), max(a, b)), 0) + 1
        assert set(edges.values()) == {2}, f"{part_id} is not closed"
        assert {len(f) for f in faces} == {4}, f"{part_id} is not all quads"
        assert QUADS[0] <= len(faces) <= QUADS[1], f"{part_id} has {len(faces)} quads"
        assert np.isfinite(verts).all(), part_id
        assert t.min() == 0 and 0 < t.max() <= 1, part_id
        print(f"{part_id:12s} cage {len(faces):3d} quads, {len(verts):3d} verts")
    w = chain_weights(np.array([0, 0.5, 1.0]), 5)
    assert np.allclose(w.sum(axis=1), 1) and w[0, 0] == 1 and w[2, 4] == 1 and w[1, 2] == 1
    print("part_shapes: ok")

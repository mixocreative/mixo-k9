"""EAR SHAPE - an upright ear's rings drawn from its outline in a front photo (numpy only, no Blender).

Job: the two pure halves of make_dog.shape_ears. (1) ear_profile reads one ear off a photo mask: the
axis from the middle of its root line to its tip, and at each height along it the ear's centre and half
width (the front view is the owner's major ear reference: width, tip rounding and splay). (2) ear_ring
builds one 8-vertex ring of the base mesh: a flat ellipse across the ear, bent into a cup that opens
forward, with its vertices in the slot order the master layout's faces expect (ring_slots).
Why rings are built, not fitted: three automatic fits (ellipse, angle and spread rings laid onto the
target ear) crossed the ear over itself (600-1,300 crossings) and fit_base then lifted it flat (2026-12-14).
Traps:
  - Every ring is a plane at right angles to ONE axis: parallel rings never cut each other however close
    they are bunched toward the root. A ring turned to follow a curved ear crossed its neighbour.
  - Slot order: ring vertex k joins vertex k of the next ring and, through the first row, of the root ring on
    the skull. The rings take the turn and phase of the ring already there (the placed template's, joined to
    the root without a twist; ring_slots), so the tube never twists; the right ear is then
    copied as the left one's mirror, never built on its own (two windings averaged by symmetrize went flat).
Run python blender/ear_shape.py for the selftest.
"""
import numpy as np

SLOTS = 8
STEP = 2 * np.pi / SLOTS


def ear_profile(mask, tip, root_in, root_out, heights, band=0.06):
    """One ear in a front-view mask (bool rows x cols). `tip`, `root_in` (the crotch between ear and crown)
    and `root_out` (where the ear's outer edge meets the head) are (x, y) mask pixels. The ear is what lies
    on the tip's side of the root line; the axis runs from that line's middle to the tip.
    Returns (base (2,), axis (2,) unit, across (2,) unit pointing away from the head's middle, length px,
    centres (k,) px along `across`, half widths (k,) px) at each of `heights` (0 root line, 1 tip).
    A height with no ear pixels gets half width 0."""
    tip, root_in, root_out = (np.asarray(p, float) for p in (tip, root_in, root_out))
    base = 0.5 * (root_in + root_out)
    axis = tip - base
    length = np.linalg.norm(axis)
    axis /= length
    across = np.array([axis[1], -axis[0]])
    across *= np.sign(across @ (root_out - root_in)) or 1.0
    line = root_out - root_in
    side = lambda q: line[0] * (q[..., 1] - root_in[1]) - line[1] * (q[..., 0] - root_in[0])
    y, x = np.nonzero(mask)
    q = np.stack([x, y], 1) + 0.5
    rel = q - base
    h, w = rel @ axis / length, rel @ across
    ear = (np.sign(side(q)) == np.sign(side(tip))) & (np.abs(w) < length) & (h < 1.2)
    centres, halves = np.zeros(len(heights)), np.zeros(len(heights))
    for i, s in enumerate(heights):
        here = w[ear & (np.abs(h - s) < band)]
        if len(here):
            centres[i], halves[i] = 0.5 * (here.max() + here.min()), 0.5 * (here.max() - here.min())
    return base, axis, across, length, centres, halves


def ring_slots(ring, centre, across, back):
    """(phase, turn) of a ring's slot order in the ear's frame: vertex k sits at angle phase + turn * k * STEP,
    angles measured from `across` toward `back`. Read off the ring already there so the new one matches it."""
    q = np.asarray(ring, float) - centre
    angle = np.arctan2(q @ back, q @ across)
    turn = 1.0 if np.angle(np.exp(1j * np.diff(np.append(angle, angle[0])))).sum() > 0 else -1.0
    phase = np.angle(np.exp(1j * (angle - turn * STEP * np.arange(len(angle)))).mean())
    return float(phase), turn


def ear_ring(centre, across, back, half_w, half_t, cup, phase, turn):
    """(8, 3) one ear ring: an ellipse `half_w` across the ear and `half_t` through it, its middle set back
    by `cup` (the opening faces forward, -back); the thickness stays `2 half_t` everywhere."""
    theta = phase + turn * STEP * np.arange(SLOTS)
    c, s = np.cos(theta), np.sin(theta)
    return (np.asarray(centre, float) + (half_w * c)[:, None] * across
            + (half_t * s + cup * s * s)[:, None] * back)


def selftest():
    # an ear in a mask: a triangle on a line, tip up; the profile narrows to the tip and splays outward
    mask = np.zeros((200, 200), bool)
    yy, xx = np.mgrid[0:200, 0:200]
    mask |= (yy > 40) & (yy < 160) & (np.abs(xx - 120) < (yy - 40) * 0.3)
    mask[150:] = True                                          # the head under the ear
    base, axis, across, length, centres, halves = ear_profile(mask, (120, 41), (85, 150), (155, 150), [0.1, 0.5, 0.9])
    assert np.allclose(axis, (0, -1), atol=0.02) and across[0] > 0, (axis, across)
    assert halves[0] > halves[1] > halves[2] > 0 and abs(halves[1] - 0.5 * 109 * 0.3) < 3, halves
    assert np.abs(centres).max() < 2, centres
    # a ring's slot order is read back as built, both turns; every ring keeps its thickness through the cup
    for turn in (1.0, -1.0):
        ring = ear_ring((1, 2, 3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 20, 6, 4, -1.96, turn)
        phase, got = ring_slots(ring, np.array([1, 2, 3]) + (0, 2, 0), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
        assert got == turn and abs(np.angle(np.exp(1j * (phase + 1.96)))) < 0.2, (turn, phase)
    ring = ear_ring((0, 0, 0), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 20, 6, 4, -1.96, -1.0)
    assert np.allclose(ring[:, 2], 0) and np.ptp(ring[:, 1]) <= 12 + 4 + 1e-9
    print("ear_shape selftest PASS")


if __name__ == "__main__":
    selftest()

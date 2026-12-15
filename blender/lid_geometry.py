"""LID GEOMETRY - where a cut eye's bones go, read off its own vertices. numpy only; run it for the selftest.

Job: rig_face_head.py hands in the cage points of one eye's eyeball, iris and lid margins; this returns the
eyeball's centre and gaze and the eye's corner line (the lids' common axis, D-FACE-1). No Blender, no
face_v2 numbers: the line is recovered from the dog's own geometry, so the eye need not be rebuilt from
its frame.
Traps:
  - face_v2.lens_ring puts each lid's margin in a PLANE through the corner line, the upper slots in one
    plane, the lower in its mirror. The line is therefore where the two fitted planes meet. Do NOT average
    the corner vertices: they belong to no lid group (slots 0 and 5).
  - The two planes are near 2 x 30 deg apart, never parallel, but a lid with fewer than 3 margin points has
    no plane: corner_line refuses it.
"""
import numpy as np


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def fit_plane(points):
    """(centroid, unit normal) of the least-squares plane through `points` (at least 3)."""
    p = np.asarray(points, float)
    if len(p) < 3:
        raise ValueError("a plane needs 3 points")
    c = p.mean(axis=0)
    return c, np.linalg.svd(p - c)[2][2]


def ball_frame(ball_pts, iris_pts):
    """(centre, gaze): the eyeball's centre (its quad sphere is symmetric, so the mean of its vertices) and
    the unit direction from it to the iris patch."""
    c = np.asarray(ball_pts, float).mean(axis=0)
    return c, unit(np.asarray(iris_pts, float).mean(axis=0) - c)


def corner_line(upper, lower, centre):
    """(pivot, axis): the line the upper and lower margin planes share. `pivot` is its point nearest `centre`
    (the eyeball's centre), `axis` a unit vector along it, signed to point toward +X (the left eye's outer
    corner; the right eye is its mirror)."""
    (cu, nu), (cl, nl) = fit_plane(upper), fit_plane(lower)
    axis = unit(np.cross(nu, nl))
    # a point on both planes: least squares of the two plane equations plus "no move along the axis"
    m = np.array([nu, nl, axis])
    point = np.linalg.solve(m, np.array([nu @ cu, nl @ cl, axis @ np.asarray(centre, float)]))
    return point, axis if axis[0] >= 0 else -axis


def lid_direction(margin, pivot, axis):
    """Unit vector from `pivot` to the middle of a lid's margin, square to `axis`: the lid bone's own Y, in
    the lid's plane."""
    d = np.asarray(margin, float).mean(axis=0) - pivot
    return unit(d - axis * (d @ axis))


def rotate_about(points, origin, axis, angle):
    """`points` turned by `angle` radians (right-hand) about the line through `origin` along `axis` (Rodrigues)."""
    k, p = unit(axis), np.asarray(points, float) - origin
    return origin + p * np.cos(angle) + np.cross(k, p) * np.sin(angle) + np.outer(p @ k, k) * (1 - np.cos(angle))


def selftest():
    import importlib.util
    import math
    import os
    spec = importlib.util.spec_from_file_location("face_v2", os.path.join(os.path.dirname(os.path.abspath(__file__)), "base_v2", "face_v2.py"))
    fv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fv)
    rng = np.random.default_rng(3)
    for _ in range(20):
        n = unit(rng.normal(size=3) + (0, -2, 0))
        a = unit(np.cross(n, rng.normal(size=3)))
        frame = (rng.normal(size=3) * 50, n, a, np.cross(n, a))
        fv.EYE_R, fv.EYE_THETA = rng.uniform(8, 12), (math.radians(rng.uniform(40, 55)), math.radians(rng.uniform(28, 38)))
        rho = fv.EYE_R + fv.LID_RINGS[2][0]
        ring = fv.lens_ring(frame, rho, fv.EYE_THETA[1])
        pivot, axis = corner_line(ring[1:5], ring[6:10], frame[0])
        want = frame[0] + n * fv.lid_pivot()[0]
        assert np.allclose(pivot, want, atol=1e-8), (pivot, want)
        assert abs(abs(axis @ a) - 1) < 1e-9 and axis[0] >= 0
        assert abs(lid_direction(ring[1:5], pivot, axis) @ axis) < 1e-12
    q = rotate_about([(1.0, 0, 0)], (0, 0, 0), (0, 0, 1), np.pi / 2)
    assert np.allclose(q, [(0, 1.0, 0)])
    pts = np.array([p for p in np.ndindex(3, 3, 3) if p != (1, 1, 1)], float) - 1
    c, g = ball_frame(pts * 4 + (5, 6, 7), pts[pts[:, 1] == -1][4:5] * 4 + (5, 6, 7))
    assert np.allclose(c, (5, 6, 7)) and np.isclose(np.linalg.norm(g), 1)
    try:
        fit_plane(np.zeros((2, 3)))
    except ValueError:
        return print("lid_geometry selftest ok")
    raise AssertionError("2-point plane accepted")


if __name__ == "__main__":
    selftest()

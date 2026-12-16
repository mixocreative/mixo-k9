"""PHOTO FIT - the dog's base mesh pulled onto ALL its breed's photos at once: outline and landmarks.

Job: for every photo view (side, front, rear, top, the 3/4 views and the head close-ups), a camera is
solved from the landmarks (images/<id>/landmarks.json, placed by eye), the dog drawn from it as a
silhouette, and then (1) vertices on the dog's outline are pushed toward the photo's outline (masks.npz,
reference/photo_masks.py) and (2) landmark vertices toward the landmark seen. Every view votes; the
moves are averaged, kept L/R symmetric and smoothed over the mesh (the moves, not the points: the loops
stay as even as they were). Rounds repeat until IoU and landmark error stop improving. The same
functions judge a finished dog (measure). numpy only: Blender's Python has nothing else.

Camera: scaled orthographic, u = s (right . X) + tx, v = -s (up . X) + ty (pixels down). The photos are
long-lens pictures, near orthographic; a perspective term would be a sixth unknown the landmarks cannot
pin (12 points, ~1 % placing error).
Traps:
  - The outline is drawn from a smoothed copy of the cage (one Catmull-Clark-like average): the cage's
    own vertices stand OUTSIDE the subdivided surface, and pushing them to the photo's edge would leave the
    printed dog a size too small.
  - A photo edge on the picture's border is the frame cutting the dog (head-34's neck): never pushed to.
  - A camera solved from the landmarks absorbs a wrong proportion: a head too big shows partly as a
    camera too far. The landmark error per view says how much is left; the outline pushes do the rest.
  - Views in BAD_PHOTOS are never in masks.npz, so never fitted to or judged.
"""
import json
import os

import numpy as np

PHOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reference", "images")
# where the camera looks FROM, in the dog's frame (X its left, -Y the nose, Z up), and which way is up in
# the picture: the starting guess the solve turns from. side/3-4 views see the dog's LEFT (nose left).
LOOK_FROM = {"side": ((1, 0, 0), (0, 0, 1)), "front": ((0, -1, 0), (0, 0, 1)), "rear": ((0, 1, 0), (0, 0, 1)),
             "top": ((0, 0, 1), (0, -1, 0)), "front-34": ((1, -1, 0.15), (0, 0, 1)), "rear-34": ((1, 1, 0.15), (0, 0, 1)),
             "head-front": ((0, -1, 0.1), (0, 0, 1)), "head-34": ((1, -0.4, 0.1), (0, 0, 1))}
HEAD_VIEWS = ("head-front", "head-34")
ROUNDS = 12          # fit rounds; each moves at most STEP of what the views ask
STEP = 0.5
SMOOTH = 4           # neighbour averages of the move field each round: no single vertex jumps
OUTLINE_PX = 1.5     # a projected vertex this close to the drawn outline is ON it
PUSH_MAX = 0.01      # the most one round pushes a vertex, as a share of the dog's height (0.04 pinched the legs, 2026-12-14)
# The landmarks the fit PULLS toward (all of them are judged): the face, the ears and the tail. Paws,
# withers, chin and stop moved the legs and back by a placing error; the outline does that job gently.
FIT_MARKS = ("nose", "eye.L", "eye.R", "ear_tip.L", "ear_tip.R", "ear_root_front.L", "ear_root_front.R",
             "ear_root_back.L", "ear_root_back.R", "tail_root", "tail_tip")


def load_views(breed_id):
    """{view: {"mask": bool (rows, cols), "k": mask px per photo px, "marks": {name: (x, y) mask px}}}."""
    data = np.load(os.path.join(PHOTOS, breed_id, "masks.npz"))
    marks = json.load(open(os.path.join(PHOTOS, breed_id, "landmarks.json")))
    views = {}
    for view in LOOK_FROM:
        if view not in data or not marks.get(view):    # a view whose landmarks are not placed has no camera (D-HEAD-BREEDS)
            continue
        rows, cols, _, pcol = (int(v) for v in data[view + ".shape"])
        k = cols / pcol
        views[view] = {"mask": np.unpackbits(data[view])[:rows * cols].reshape(rows, cols).astype(bool), "k": k,
                       "marks": {n: np.array(p, float) * k for n, p in marks.get(view, {}).items()}}
    return views


def basis(look_from, up):
    b = np.array(look_from, float)
    b /= np.linalg.norm(b)
    right = np.cross(up, b)
    right /= np.linalg.norm(right)
    return np.array([right, np.cross(b, right), b])


def rodrigues(w):
    a = np.linalg.norm(w)
    if a < 1e-12:
        return np.eye(3)
    k = w / a
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def project(cam, points):
    R, s, t = cam
    return np.stack([s * points @ R[0] + t[0], -s * points @ R[1] + t[1]], 1)


def solve_camera(view, marks, model):
    """The camera (R rows right/up/back, s px per mm, t) laying the model's landmarks (name: point) on the
    photo's, by Gauss-Newton on turn, log-scale and shift from the view's starting guess."""
    names = [n for n in marks if n in model]
    P = np.array([model[n] for n in names])
    Q = np.array([marks[n] for n in names])
    R = basis(*LOOK_FROM[view])
    u0 = np.stack([P @ R[0], -P @ R[1]], 1)
    s = np.sqrt(((Q - Q.mean(0)) ** 2).sum() / ((u0 - u0.mean(0)) ** 2).sum())
    x = np.zeros(6)
    x[3], x[4:] = np.log(s), Q.mean(0) - s * u0.mean(0)

    def resid(x):
        Rx = rodrigues(x[:3]) @ R.T
        return (project((Rx.T, np.exp(x[3]), x[4:]), P) - Q).ravel()
    for _ in range(30):
        r = resid(x)
        J = np.stack([(resid(x + e) - r) / 1e-6 for e in np.eye(6) * 1e-6], 1)
        dx = np.linalg.lstsq(J.T @ J + 1e-6 * np.eye(6), -J.T @ r, rcond=None)[0]
        x += dx
        if np.abs(dx).max() < 1e-7:
            break
    return (rodrigues(x[:3]) @ R.T).T, float(np.exp(x[3])), x[4:].copy()


def raster(cam, points, tris, shape):
    """The silhouette of the triangles from the camera, a bool image (rows, cols)."""
    uv = project(cam, points)
    out = np.zeros(shape, bool)
    for a, b, c in uv[tris]:
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
        x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, shape[1] - 1), min(y1, shape[0] - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-12:
            continue
        w1 = ((gx - a[0]) * (c[1] - a[1]) - (gy - a[1]) * (c[0] - a[0])) / d
        w2 = ((b[0] - a[0]) * (gy - a[1]) - (b[1] - a[1]) * (gx - a[0])) / d
        out[y0:y1 + 1, x0:x1 + 1] |= (w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1)
    return out


def edge_pixels(mask, frame=False):
    """(n, 2) x, y of the mask's edge pixels; without `frame`, those on the picture's border are left out."""
    m = mask.copy()
    inner = m.copy()
    inner[1:-1, 1:-1] = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
    edge = m & ~inner
    if not frame:
        edge[:2], edge[-2:], edge[:, :2], edge[:, -2:] = False, False, False, False
    y, x = np.nonzero(edge)
    return np.stack([x, y], 1).astype(float) + 0.5


def nearest(src, dst, chunk=512):
    """Index into dst of each src point's nearest (brute force in chunks: a few thousand points)."""
    out = np.empty(len(src), int)
    for i in range(0, len(src), chunk):
        out[i:i + chunk] = np.argmin(((src[i:i + chunk, None] - dst[None]) ** 2).sum(2), 1)
    return out


def measure(views, points, tris, model, cams=None):
    """{view: {"iou", "landmarkMm", "cam"}} of a mesh: its triangles' silhouette against each photo's.
    `cams` = {view: camera} frozen cameras used as given; default (None) re-solves each from `model`."""
    out = {}
    for view, v in views.items():
        cam = cams[view] if cams and view in cams else solve_camera(view, v["marks"], model)
        drawn = raster(cam, points, tris, v["mask"].shape)
        names = [n for n in v["marks"] if n in model]
        err = np.linalg.norm(project(cam, np.array([model[n] for n in names])) - np.array([v["marks"][n] for n in names]), axis=1)
        out[view] = {"iou": float((drawn & v["mask"]).sum() / max((drawn | v["mask"]).sum(), 1)),
                     "landmarkMm": float(err.mean() / cam[1]), "cam": cam, "drawn": drawn,
                     "worst": (names[int(np.argmax(err))], float(err.max() / cam[1]))}
    return out


# Landmarks seen in two or more views are placed in 3D (triangulated through the solved cameras) and the
# head is warped onto them once, before the rounds: the French Bulldog's chin sat 31 mm too high and its
# stop 19 mm too low (a flat, tall face read as a pig snout), more than capped rounds ever move.
WARP_MARKS = ("nose", "eye.L", "stop", "chin", "ear_root_front.L", "ear_root_back.L")


def triangulate(views, seen, names):
    """{name: 3D point} of each landmark seen in 2+ views: least squares through every solved camera,
    then made L/R symmetric (midline names on X = 0, a .L point averaged with its .R partner mirrored)."""
    out = {}
    for n in names:
        rows, rhs = [], []
        for view, v in views.items():
            if n in v["marks"]:
                R, s, t = seen[view]["cam"]
                rows += [s * R[0], -s * R[1]]
                rhs += [v["marks"][n][0] - t[0], v["marks"][n][1] - t[1]]
        if len(rows) >= 4:
            out[n] = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)[0]
    for n in list(out):
        if n.endswith(".L") and n[:-2] + ".R" in out:
            out[n] = 0.5 * (out[n] + out[n[:-2] + ".R"] * (-1, 1, 1))
        elif not n.endswith((".L", ".R")):
            out[n][0] = 0.0
    return out


def smoothed(points, mean):
    """A stand-in for the subdivided surface: the cage, half-way to its neighbours' mean."""
    return 0.5 * points + 0.5 * mean(points)


def fit(views, points, quads, mean, landmarks, mirror, keep, height, outline=None, outward=None, ears=(), rounds=ROUNDS,
        warp=None, anchors=(), cams=None):
    """The cage `points` moved toward every view's outline and the FIT_MARKS landmarks. `landmarks` =
    {name: vertex indices} (their mean is the landmark); `mean` = the neighbour-mean function; `keep` =
    vertices never moved one by one. `outline` (bool per vertex) = may be pushed by an outline (the
    owner: only above the elbows and hocks); `outward` (bool) = pushed only outward (legs, tail, ears).
    `ears` = [(vertex indices, side)]: each ear moved as a whole shape (similarity to its landmarks).
    `warp(src, dst)` (breed_landmarks.warp) and `anchors` (vertices that must stay, e.g. the body behind
    the neck): the one-off head warp onto the triangulated WARP_MARKS. `cams` = frozen cameras (see measure); default re-solves.
    Returns (points, [per-round {"iou": mean, "landmarkMm": mean}])."""
    tris = np.concatenate([quads[:, :3], quads[:, [0, 2, 3]]])
    free = np.ones(len(points), bool)
    free[keep] = False
    outline = np.ones(len(points), bool) if outline is None else outline
    outward = np.zeros(len(points), bool) if outward is None else outward
    history, best = [], (None, np.inf)
    if warp is not None:
        proxy = smoothed(points, mean)
        model = {n: proxy[i].mean(0) for n, i in landmarks.items()}
        photo = triangulate(views, measure(views, proxy, tris, model, cams), WARP_MARKS)
        src = {n: model[n] for n in photo} | {f"a{i}": proxy[i] for i in anchors}   # never "_" names: warp() skips them
        dst = dict(photo) | {f"a{i}": proxy[i] for i in anchors}
        moved = warp(src, dst)(proxy) - proxy
        moved[~free] = 0
        points = points + moved
        points = 0.5 * (points + points[mirror] * (-1, 1, 1))
    for _ in range(rounds):
        proxy = smoothed(points, mean)
        model = {n: proxy[i].mean(0) for n, i in landmarks.items()}
        seen = measure(views, proxy, tris, model, cams)
        score = np.mean([1 - s["iou"] for s in seen.values()]) * height + np.mean([s["landmarkMm"] for s in seen.values()])
        history.append({"iou": round(float(np.mean([s["iou"] for s in seen.values()])), 4),
                        "landmarkMm": round(float(np.mean([s["landmarkMm"] for s in seen.values()])), 2),
                        "views": {k: [round(v["iou"], 3), round(v["landmarkMm"], 1), v["worst"][0], round(v["worst"][1], 1)] for k, v in seen.items()}})
        if score >= best[1] - 1e-3:
            break
        best = (points.copy(), score)
        move, votes = np.zeros_like(points), np.zeros(len(points))
        for view, v in views.items():
            R, s, t = seen[view]["cam"]
            uv = project(seen[view]["cam"], proxy)
            drawn_edge = edge_pixels(seen[view]["drawn"], frame=True)
            on = np.nonzero((np.linalg.norm(uv - drawn_edge[nearest(uv, drawn_edge)], axis=1) < OUTLINE_PX) & outline)[0]
            photo_edge = edge_pixels(v["mask"])
            if len(on) and len(photo_edge):
                d2 = photo_edge[nearest(uv[on], photo_edge)] - uv[on]
                d3 = (d2[:, :1] * R[0] - d2[:, 1:] * R[1]) / s          # pixels down = up negative
                length = np.linalg.norm(d3, axis=1, keepdims=True)
                d3 *= np.minimum(1, PUSH_MAX * height / np.maximum(length, 1e-9))
                out_way = proxy[on] - mean(proxy)[on]                      # outward: away from the neighbours' mean
                d3[outward[on] & ((d3 * out_way).sum(1) < 0)] = 0
                np.add.at(move, on, d3)
                np.add.at(votes, on, 1)
            for name, idx in landmarks.items():                       # a landmark seen pulls its vertices
                if name in v["marks"] and name in FIT_MARKS:
                    d2 = v["marks"][name] - project(seen[view]["cam"], model[name][None])[0]
                    move[idx] += 2 * (d2[0] * R[0] - d2[1] * R[1]) / s
                    votes[idx] += 2
        move = np.where(votes[:, None] > 0, move / np.maximum(votes, 1)[:, None], 0)
        for _ in range(SMOOTH):
            move = 0.5 * move + 0.5 * mean(move)
        whole = [(idx, similarity(points[idx], points[idx] + move[idx])) for idx, _ in ears]   # before the keep mask zeroes them
        move[~free] = 0
        points = points + STEP * move
        for idx, turn in whole:
            points[idx] = points[idx] + STEP * (turn(points[idx]) - points[idx])
        points = 0.5 * (points + points[mirror] * (-1, 1, 1))         # L/R the same: average with the mirror
    return best[0] if best[0] is not None else points, history


def similarity(src, dst, least=1.0):
    """The move-turn-scale (Umeyama) taking src onto dst, as a function; its scale kept at `least` or more
    (a shrunk ear loses the thickness it was built with: 1.0 by default)."""
    a, b = src.mean(0), dst.mean(0)
    u, sv, vt = np.linalg.svd((dst - b).T @ (src - a))
    d = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    turn = u @ d @ vt
    scale = max(least, (sv * np.diag(d)).sum() / max(((src - a) ** 2).sum(), 1e-12))
    return lambda q: (q - a) @ (scale * turn).T + b


def selftest():
    """A box seen from the side, too short by 20 %: the fit makes it longer, and the camera solve finds a
    known camera back from its own landmarks."""
    R = basis(*LOOK_FROM["front-34"])
    cam = (R, 2.0, np.array([300.0, 200.0]))
    pts = np.random.default_rng(0).normal(size=(12, 3)) * 30
    model = {str(i): p for i, p in enumerate(pts)}
    marks = {str(i): q for i, q in enumerate(project(cam, pts))}
    R2, s2, t2 = solve_camera("front-34", marks, model)
    assert abs(s2 - 2.0) < 1e-4 and np.abs(R2 - R).max() < 1e-4 and np.abs(t2 - cam[2]).max() < 1e-3, (s2, t2)
    assert raster(cam, pts, np.array([[0, 1, 2]]), (400, 600)).sum() > 0
    m = np.zeros((10, 10), bool)
    m[2:8, 3:7] = True
    assert len(edge_pixels(m)) == 2 * 6 + 2 * 4 - 4
    views = {v: {"marks": {"nose": project(c, np.array([[3.0, -40.0, 20.0]]))[0]}} for v, c in
             (("side", (basis(*LOOK_FROM["side"]), 1.5, np.zeros(2))), ("top", (basis(*LOOK_FROM["top"]), 2.0, np.ones(2))))}
    seen = {v: {"cam": c} for v, c in (("side", (basis(*LOOK_FROM["side"]), 1.5, np.zeros(2))), ("top", (basis(*LOOK_FROM["top"]), 2.0, np.ones(2))))}
    assert np.abs(triangulate(views, seen, ["nose"])["nose"] - (0, -40, 20)).max() < 1e-6   # and put on the middle line
    turn = similarity(pts, pts * 1.2 + 5)
    assert np.abs(turn(pts) - (pts * 1.2 + 5)).max() < 1e-6
    c = pts.mean(0)
    assert np.abs(similarity(pts, pts * 0.5, 0.85)(pts) - ((pts - c) * 0.85 + 0.5 * c)).max() < 1e-6     # never shrunk below 0.85
    print("photo_fit selftest PASS")


if __name__ == "__main__":
    selftest()

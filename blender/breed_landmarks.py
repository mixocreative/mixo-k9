"""
BREED LANDMARKS - one job: find the landmarks of a standing dog from its surface alone, and build the
smooth space warp that carries one dog's landmarks onto another's. Plain numpy, no Blender: the same
rule measures the master cage's smooth surface and a generated reference, so a bias in a rule (the
"stop" is a little high, say) is the same on both and cancels in the warp.

  marks = find(points, contour, m)      # {name: (x >= 0, y, z)}; x = 0 is the middle line; eye_y=... for the master
  move = warp(find(master...), find(reference...))   # points (n, 3) -> points (n, 3), both sides alike

Inputs: `points` (n, 3) surface points, metres, nose to -Y, Z up, paws on Z = 0; `contour` the closed
outline (n, 2) of (y, z) where the middle plane cuts the dog (make_labrador_cage.mid_contour); `m` the
coarse measure of the same points (make_labrador_cage.measure: paws, underline, back, width).

What is found and how (all on the outline unless said):
  nose        the foremost point above the back's height
  skull       the highest point of the top line before the forepaws (ears stand off the middle plane)
  stop, nape  the deepest point under the chord nose-skull, and under the chord skull-withers
  throat, forechest   the outline's two turns between the chin and the brisket (chord nose-brisket)
  jaw         the underline's point below the stop: muzzle depth
  back.*, belly.*     top and under line at set shares of the way from the forepaws to the hind paws
  side.*, hip.*, rump (from points) the trunk's half width, the top of the back beside the middle
              line (a curled tail lies ON the middle line and must not lift the croup) and the buttock
  muzzle.side, skull.side (from points) half widths of the muzzle and of the skull in front of the ears
  fore.* / hind.*     (from points) each leg's front, rear, middle and outside at set heights
  tail.tip    (from points) the far end of the tail, never steeper than 45 degrees, never a stub
              shorter than 0.3 of the back's height
NOT found: eyes, ear roots, jaw corner, the single joints (elbow, wrist, stifle, hock). A generated
surface has no lids and its joints are soft; they ride the warp between the landmarks round them.
The eye and the tail's root are PLACED, not found: eye_like() and tail_root_like() put the master's
own eye and tail root where they lie relative to the landmarks that were found.
tail_and_ears() says which reference points are tail or ear, for the wrap to leave alone.

Traps:
  - A reference that does not stand (sits, lies) or whose head hangs below its back is measured wrong.
  - Topknots, manes and beards are skull, nape and jaw to these rules: a coated breed gets a head the
    size of its coat. Read the pictures.
"""

import numpy as np

TRUNK_T = (0.0, 0.25, 0.5, 0.75, 1.0)   # shares of the way from the forepaws to the hind paws
LEG_F = (0.06, 0.25, 0.45, 0.65)        # shares of the underline's height where a leg is measured


def _cross(path, a, b):
    """Signed distance of every path point from the chord a->b; below the chord (going rearward) is < 0."""
    d = path[b] - path[a]
    d = d / max(np.linalg.norm(d), 1e-9)
    rel = path - path[a]
    return d[0] * rel[:, 1] - d[1] * rel[:, 0]


def _turn(path, a, b, sign, lo=0.0, hi=1.0):
    """Index between a and b where the path is farthest from the chord on side `sign` (-1 below)."""
    if b - a < 3:
        return (a + b) // 2
    i0, i1 = a + int((b - a) * lo), a + max(int((b - a) * hi), 2)
    return i0 + int(np.argmax(sign * _cross(path, a, b)[i0:i1 + 1]))


def _dent(path, a, b, floor):
    """Index between a and b of the deepest dent in the path: the point farthest inside the taut string
    laid over it (its convex hull on the outer side). A chord from end to end misses the stop of a
    domed head, whose forehead bulges past the chord. None when the path has no dent deeper than `floor`."""
    part = path[a:b + 1]
    if len(part) < 5:
        return None
    side = _cross(part, 0, len(part) - 1)
    out = 1.0 if side.max() > -side.min() else -1.0                       # which side of the chord is outside
    hull = [0]
    for i in range(1, len(part)):                                           # the string: a monotone walk, popping dents
        while len(hull) > 1:
            p, q = part[hull[-2]], part[hull[-1]]
            if out * ((q[0] - p[0]) * (part[i][1] - p[1]) - (q[1] - p[1]) * (part[i][0] - p[0])) >= 0:
                hull.pop()
            else:
                break
        hull.append(i)
    deep = np.zeros(len(part))
    for i, j in zip(hull, hull[1:]):
        if j - i > 1:
            deep[i:j + 1] = np.abs(_cross(part, i, j)[i:j + 1])
    return a + int(deep.argmax()) if deep.max() > floor else None


def _without_spikes(path, window, slack):
    """The path without what stands on it narrower than `window` along y: an ear that crosses the middle plane."""
    y = np.arange(path[:, 0].min(), path[:, 0].max() + window, window / 8)
    z = np.full(len(y), -np.inf)
    np.maximum.at(z, np.clip(np.searchsorted(y, path[:, 0]), 0, len(y) - 1), path[:, 1])
    z = np.interp(y, y[np.isfinite(z)], z[np.isfinite(z)])
    padded = np.pad(z, 4, mode="edge")
    worn = np.min([padded[i:i + len(z)] for i in range(9)], axis=0)
    padded = np.pad(worn, 4, mode="edge")
    opened = np.max([padded[i:i + len(z)] for i in range(9)], axis=0)
    return path[:, 1] <= np.interp(path[:, 0], y, opened) + slack


def _first(path, y, start=0):
    """First index at or after `start` where the path has reached y (going rearward)."""
    hits = np.nonzero(path[start:, 0] >= y)[0]
    return start + int(hits[0]) if len(hits) else len(path) - 1


def find(points, contour, m, eye_y=None, tail_over_back=False):
    """The landmarks (see the top of the file). `eye_y`: the y of the dog's eye when it is KNOWN, which it
    is for the master cage and never for a reference; the stop is then put just in front of it.
    Why: the cage's nose pad stands proud of the muzzle and the dent behind it is deeper than the cage's
    real stop, so the deepest-dent rule finds the wrong place on the one dog whose stop we know.
    `tail_over_back`: see tail_and_ears."""
    p = np.asarray(points, float)
    c = np.asarray(contour, float)
    ax = np.abs(p[:, 0])
    fp, hp = m["y"][1], m["y"][2]
    length, under, back, width = hp - fp, m["z"][1], m["z"][2], m["width"]
    marks = {}

    # The outline, walked from the nose both ways: `top` over the skull and back, `low` under the jaw and belly.
    head = np.where(c[:, 1] > 0.6 * back, c[:, 0], np.inf)
    nose = int(np.argmin(head))
    loop = np.roll(c, -nose, axis=0)
    step = np.r_[0, np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]
    a, b = loop[np.searchsorted(step, 0.15 * back)], loop[::-1][np.searchsorted(step[-1] - step[::-1], 0.15 * back)]
    top, low = (loop, np.roll(loop[::-1], 1, axis=0)) if a[1] > b[1] else (np.roll(loop[::-1], 1, axis=0), loop)

    withers = _first(top, fp)
    plain = _without_spikes(top[:withers + 1], 0.12 * back, 0.012 * back)
    plain[0] = True
    top = np.concatenate([top[:withers + 1][plain], top[withers + 1:]])
    withers = int(plain.sum()) - 1
    # The crown of a flat-topped head is anywhere along it: take the middle of all that is nearly as high.
    high = np.nonzero(top[:withers + 1, 1] > top[:withers + 1, 1].max() - 0.03 * back)[0]
    skull = int(high[len(high) // 2])
    stop = _dent(top, 0, skull, 0.008 * back)
    stop = (skull // 2) if stop is None else stop           # a head with no stop (Greyhound): half way along
    if eye_y is not None:                                   # 0.12: where the cage's stop ring stands between eye and nose
        stop = min(_first(top, eye_y - 0.12 * (eye_y - top[0, 0])), skull)
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(top[skull:withers + 1], axis=0), axis=1))]
    nape = skull + int(np.searchsorted(along, along[-1] / 2))  # the neck's top line half way: a dent is not always there
    brisket = _first(low, fp + 0.25 * length)
    throat = _turn(low, 0, brisket, 1)
    fore = throat + int(np.argmin(low[throat:brisket + 1, 0]))  # the forechest: foremost under the throat
    if fore - throat < 0.05 * (brisket - throat):               # a neck that only falls back: the outline's turn instead
        fore = _turn(low, throat, brisket, -1)
    jaw = _first(low, top[stop, 0])
    for name, path, i in (("nose", top, 0), ("stop", top, stop), ("skull", top, skull), ("nape", top, nape), ("withers", top, withers),
                          ("jaw", low, min(jaw, throat)), ("throat", low, throat), ("forechest", low, fore)):
        marks[name] = (0.0, *path[i])
    for t in TRUNK_T[1:3]:
        marks[f"back.{t}"] = (0.0, *top[_first(top, fp + t * length, withers)])
    for t in TRUNK_T[1:4]:
        marks[f"belly.{t}"] = (0.0, *low[_first(low, fp + t * length, fore)])

    # The level of the back, from its middle: behind that a tail curled over the croup is in the way, and
    # in front the withers rise. Level, not a fitted line: a fitted line follows the withers down and
    # calls the whole croup "tail".
    middle = top[_first(top, fp + 0.25 * length, withers):_first(top, fp + 0.55 * length, withers) + 1]
    slope, level = 0.0, float(np.median(middle[:, 1])) if len(middle) else back
    # Not points (names start with "_"): read by tail_and_ears, skipped by warp.
    marks["_backline"] = (float(slope), float(level))
    crest = top[:withers + 1]
    order = np.argsort(crest[:, 0])
    marks["_crest"] = (crest[order, 0], crest[order, 1])

    # The trunk from the side points: half width, and behind the middle the top of the back BESIDE the middle line.
    # Trap: a dog stood with its hind paws out behind it (a show stance) has no trunk over those paws;
    # the last station would measure the legs, and the croup and tail root would be set at hock height.
    # A station with no trunk over it (behind the seat) is moved to where the master's last one lies
    # before its seat. Only then: stations of a dog that stands a little stretched are left alone.
    wide = np.quantile(np.abs(p[(np.abs(p[:, 1] - fp - 0.75 * length) < 0.05 * length) & (p[:, 2] > under)][:, 0]), 0.97)
    seat_y = p[(p[:, 2] > 0.55 * back) & (p[:, 2] < 0.8 * back) & (ax > 0.5 * wide) & (p[:, 1] > hp - 0.3 * length)][:, 1].max()
    for t in TRUNK_T:
        y = fp + t * length if fp + t * length <= seat_y else seat_y - 0.09 * length
        slab = p[(np.abs(p[:, 1] - y) < 0.05 * length) & (p[:, 2] > under)]
        w = float(np.quantile(np.abs(slab[:, 0]), 0.97))
        marks[f"side.{t}"] = (w, y, float(np.median(slab[np.abs(slab[:, 0]) > 0.8 * w][:, 2])))
        if t >= 0.5:
            beside = [slab[(s * slab[:, 0] > 0.45 * w) & (s * slab[:, 0] < 0.65 * w)][:, 2] for s in (1, -1)]
            marks[f"hip.{t}"] = (0.55 * w, y, float(min(min(z.max() for z in beside if len(z)), slope * y + level + 0.06 * back)))
    hip_w = marks["side.1.0"][0]
    seat = p[(p[:, 2] > 0.55 * back) & (p[:, 2] < 0.8 * back) & (ax > 0.5 * hip_w) & (p[:, 1] > hp - 0.3 * length)]
    marks["rump"] = (0.6 * hip_w, float(seat[:, 1].max()), 0.68 * back)

    # The head's half widths: the muzzle half way along, and the skull between stop and crown at the stop's height
    # (in front of where ears are set, so a drop ear does not count as skull).
    n, s, k, j = (np.array(marks[name][1:]) for name in ("nose", "stop", "skull", "jaw"))
    pad = 0.02 * back
    deep = max(k[1] - j[1], 4 * pad)
    y0, y1 = n[0] + 0.25 * (s[0] - n[0]), n[0] + 0.75 * (s[0] - n[0])
    snout = p[(p[:, 1] > y0 - pad) & (p[:, 1] < y1 + pad) & (p[:, 2] > j[1] - pad) & (p[:, 2] < s[1] + pad)]
    marks["muzzle.side"] = (float(np.quantile(np.abs(snout[:, 0]), 0.95)), (y0 + y1) / 2, (j[1] + min(s[1], n[1] + deep)) / 2)
    cheek = p[(p[:, 1] > s[0] - pad) & (p[:, 1] < max(k[0], s[0] + 2 * pad)) & (np.abs(p[:, 2] - s[1]) < 0.3 * deep)]
    marks["skull.side"] = (float(np.quantile(np.abs(cheek[:, 0]), 0.9)), (s[0] + max(k[0], s[0] + 2 * pad)) / 2, s[1])

    # The legs: at set heights, front, rear, middle and outside. Off the middle line only, so a tail that
    # hangs between the hocks or a brisket lower than the underline is not taken for leg.
    seed = {"fore": fp, "hind": hp}
    for leg, mine in (("fore", p[:, 1] < fp + 0.3 * length), ("hind", p[:, 1] > hp - 0.3 * length)):
        for f in LEG_F:
            cut = p[mine & (np.abs(p[:, 2] - f * under) < 0.04 * under) & (ax > 0.3 * m["pawX"])]
            if len(cut) < 8:
                continue
            # Only the run of points joined to the leg below: a hanging tail stands apart behind it.
            cut = cut[np.argsort(cut[:, 1])]
            at = int(np.argmin(np.abs(cut[:, 1] - seed[leg])))
            gaps = np.nonzero(np.diff(cut[:, 1]) > 0.03 * back)[0]
            first = gaps[gaps < at].max() + 1 if (gaps < at).any() else 0
            last = gaps[gaps >= at].min() if (gaps >= at).any() else len(cut) - 1
            cut = cut[first:last + 1]
            seed[leg] = float(np.median(cut[:, 1]))
            x, (y0, y1) = float(np.abs(cut[:, 0]).mean()), np.quantile(cut[:, 1], (0.02, 0.98))
            z = f * under
            marks[f"{leg}.{f}.front"], marks[f"{leg}.{f}.rear"] = (x, y0, z), (x, y1, z)
            marks[f"{leg}.{f}.out"] = (float(np.quantile(np.abs(cut[:, 0]), 0.98)), (y0 + y1) / 2, z)
            if f == LEG_F[0]:
                marks[f"{leg}.ground"] = (x, (y0 + y1) / 2, 0.0)

    # The tail's far end, measured from above the rump (of a curled tail, the far side of the curl; of no
    # tail, a stub). The cage's own tail is not wrapped, so this is all that sizes and aims it.
    root = np.array((0.0, marks["rump"][1], slope * marks["rump"][1] + level))
    tail = p[tail_and_ears(marks, m, tail_over_back)(p) & (p[:, 1] > marks["hip.0.5"][1])
             & ((p[:, 2] > level - 0.15 * back) | (ax < 0.5 * hip_w))]   # not a hind leg stood out behind the rump: a hanging tail is on the middle
    stub = 0.3 * back      # no shorter: the cage's tail squashed to less folds into itself (a bob or no tail is a part's job)
    tip = tail[np.argmax(np.linalg.norm(tail - root, axis=1))] if len(tail) > 30 else root + (0, stub, 0)
    if np.linalg.norm(tip - root) < stub:
        tip = root + (0, stub, 0)
    # Trap: the far side of a tail curled over the back lies in FRONT of its root, and a cage tail aimed
    # there is folded onto the croup and passes through it. Even a tail stood straight up drags the croup
    # into a hump (the warp turns the skin round the root with it): no steeper than 45 degrees, same length.
    reach, rise = float(np.linalg.norm(tip - root)), tip[2] - root[2]
    if tip[1] - root[1] < rise:
        tip = root + np.array((0, 1, 1)) * reach / np.sqrt(2)
    marks["tail.tip"] = (0.0, float(tip[1]), float(tip[2]))
    marks["_tail"] = (0.0, marks["rump"][1], marks["hip.1.0"][2])     # near where a tail leaves the croup: see tail_root_like
    return marks


def tail_root_like(master, master_root, breed, m_master, m_breed):
    """Where the breed's tail leaves its croup, as the landmark "tail.root": as far from the breed's rump
    and croup height as the master's own tail root (known from the cage) is from the master's, in
    back heights. Without it nothing ties the cage tail's root down and it stands proud of the croup."""
    scale = m_breed["z"][2] / m_master["z"][2]
    return tuple(np.array(breed["_tail"]) + (np.array(master_root) - np.array(master["_tail"])) * scale)


def eye_like(master, master_eye, breed, points):
    """Where the breed's eye is, as the landmark "eye": a generated surface has no lids to find, so it is
    put where the master's eye sits relative to stop, crown and skull width (across and up), on the
    breed's own surface there (fore and aft). `master_eye` is the master's eye (x > 0, y, z)."""
    def frame(marks):
        return marks["stop"], max(marks["skull"][2] - marks["stop"][2], 1e-4), marks["skull.side"][0]
    (stop, rise, wide), (stop_b, rise_b, wide_b) = frame(master), frame(breed)
    x, z = master_eye[0] / wide * wide_b, stop_b[2] + (master_eye[2] - stop[2]) / rise * rise_b
    p = np.asarray(points, float)
    near = p[(np.abs(p[:, 0] - x) < 0.2 * wide_b) & (np.abs(p[:, 2] - z) < 0.2 * rise_b) & (p[:, 1] < breed["nape"][1])]
    y = float(np.quantile(near[:, 1], 0.1)) if len(near) > 5 else stop_b[1] + (master_eye[1] - stop[1]) / wide * wide_b
    return (float(x), y, float(z))


def warp(master, breed, smooth=0.0, without=()):
    """The thin-plate warp (kernel r, plus a straight part) that carries the landmarks `master` onto
    `breed`: points (n, 3) -> points (n, 3). Landmarks off the middle line count on both sides, so the
    warp is the same left and right. `smooth` (metres) lets it miss each landmark a little instead of
    bending hard between two that disagree: raise it when the warped surface crosses itself.
    `without` names landmarks to leave out."""
    names = [k for k in master if k in breed and not k.startswith("_") and k not in without]
    src, dst = (np.array([d[k] for k in names], float) for d in (master, breed))
    off = src[:, 0] > 1e-6
    flip = np.array((-1.0, 1.0, 1.0))
    src, dst = np.concatenate([src, src[off] * flip]), np.concatenate([dst, dst[off] * flip])
    n = len(src)
    system = np.zeros((n + 4, n + 4))
    system[:n, :n] = np.linalg.norm(src[:, None] - src[None], axis=2) + smooth * np.eye(n)
    system[:n, n:] = system[n:, :n].T[:] = np.column_stack([np.ones(n), src])
    weights = np.linalg.solve(system, np.concatenate([dst, np.zeros((4, 3))]))

    def move(points):
        q = np.asarray(points, float)
        return np.linalg.norm(q[:, None] - src[None], axis=2) @ weights[:n] + np.column_stack([np.ones(len(q)), q]) @ weights[n:]
    return move


def tail_and_ears(marks, m, tail_over_back=False):
    """A test for reference points that are TAIL or EAR, which the body must not be wrapped onto (both
    are swappable parts): points (n, 3) -> bool (n). Tail: well above the level of the back behind the
    middle of the trunk, or behind the rump above the hocks. Ear: on the head, higher than the middle
    line's own top there (a skull falls away to the sides; what stands above its crest line is ear).
    `tail_over_back`: the breed carries its tail curled ON the croup (Pug, Shiba). The curl lies on
    the croup's top and down one side of it, so no height tells it from body: the whole upper croup
    (from a fifth of the way from mid-trunk to rump, down to 15 % of the back's height under its level) is
    then not wrapped, and stays the warped master's. Without it the flank is pulled out onto the
    curl and the croup gets a box-shaped lump.
    Trap: not for other breeds; theirs would lose a croup the reference does show."""
    back = m["z"][2]
    slope, level = marks["_backline"]
    mid_y = marks["hip.0.5"][1]
    crest_y, crest_z = marks["_crest"]
    front, rear = marks["stop"][1], marks["nape"][1]
    # The crest line as a height over y: the highest of the outline near that y, so a steep forehead is not "ear".
    grid = np.linspace(front, rear, 40)
    reach = 1.5 * (grid[1] - grid[0])
    height = np.array([crest_z[np.abs(crest_y - y) <= reach].max() if (np.abs(crest_y - y) <= reach).any() else -np.inf for y in grid])
    height = np.where(np.isfinite(height), height, height[np.isfinite(height)].max())

    def test(points):
        q = np.asarray(points, float)
        tail = (q[:, 1] > mid_y) & (q[:, 2] > slope * q[:, 1] + level + 0.10 * back)
        if tail_over_back:
            tail |= (q[:, 1] > mid_y + (marks["rump"][1] - mid_y) / 5) & (q[:, 2] > level - 0.15 * back)
        tail |= (q[:, 1] > marks["rump"][1] + 0.03 * back) & (q[:, 2] > 0.45 * back)
        ear = (q[:, 1] < rear) & (q[:, 1] > front) & (q[:, 2] > np.interp(q[:, 1], grid, height) + 0.02 * back)
        return tail | ear
    return test


if __name__ == "__main__":                      # self-check: a warp meets its landmarks and is mirror-symmetric
    a = {"p": (0, 0, 0), "q": (0, 1, 0), "r": (0, 0, 1), "s": (0.3, 0.5, 0.5), "t": (0, 1, 1)}
    b = {"p": (0, 0, 0), "q": (0, 2, 0), "r": (0, 0, 1), "s": (0.5, 1.0, 0.5), "t": (0, 2, 1.2)}
    move = warp(a, b)
    assert np.allclose(move(np.array(list(a.values()))), np.array(list(b.values())), atol=1e-9)
    left, right = move(np.array([(0.2, 0.4, 0.3)])), move(np.array([(-0.2, 0.4, 0.3)]))
    assert np.allclose(left * (-1, 1, 1), right) and abs(move(np.array([(0.0, 0.3, 0.3)]))[0, 0]) < 1e-12
    print("breed_landmarks: ok")

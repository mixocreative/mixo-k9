"""SEAT V2 - where the app will put a base v2 part's root, read from a packaged breed GLB. numpy only.

export_parts_v2.py needs the answer before it writes a part: the app (src/engine/parts/fitPart.ts) moves a
part's ROOT JOINT onto `findRootAnchor` of the body's socket rim and scales the part by the breed's chain length
over the part's own. A v2 part is authored in the base's own space, so it lands unmoved only if its root joint
already sits on that anchor and its chain is as long as the breed's. This module reads the rim, the anchor and
the chain length from the GLB the app reads, the same way the app does.
Trap: `socket_rim` and `root_anchor` mirror cutOwnSkin.ts and fitPart.findRootAnchor; change them together.
  python blender/base_v2/seat_v2.py    (selftest)
"""
import json
import struct

import numpy as np

SOCKET_TAG = 0.99      # src/engine/limits.ts: a socket patch vertex is tagged at 1, its subdivided spill below


def read_glb(path):
    """(gltf document, accessor(i) -> numpy array) for a .glb. Reads interleaved buffers (byteStride): the
    packager interleaves every vertex attribute into one view, and a reader that ignores the stride reads
    the neighbouring attributes as data."""
    with open(path, "rb") as file:
        data = file.read()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    blob = data[20 + length + 8:]
    kinds = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    widths = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

    def accessor(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind, width = np.dtype(kinds[a["componentType"]]), widths[a["type"]]
        size = kind.itemsize * width
        stride = view.get("byteStride", size)
        raw = np.frombuffer(blob, np.uint8, stride * (a["count"] - 1) + size, view.get("byteOffset", 0) + a.get("byteOffset", 0))
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], size), (stride, 1)).copy().view(kind)
        return rows if width > 1 else rows[:, 0]
    return doc, accessor


def joint_heads(doc, accessor):
    """{joint name: head in model space} from the skin's inverse binds (fitPart.readJointHead)."""
    skin = doc["skins"][0]
    binds = accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4)      # column-major: m[col][row]
    return {doc["nodes"][j]["name"]: -(b[:3, :3] @ b[3, :3]) for j, b in zip(skin["joints"], binds)}


def socket_rim(triangles, tagged):
    """The rim the app cuts: faces with all three corners tagged go; the rim is the kept faces' edges whose
    other side went, in the kept faces' own direction (cutOwnSkin's loop order). One loop, or an error."""
    drop = tagged[triangles].all(axis=1)
    gone = {(int(t[e]), int(t[(e + 1) % 3])) for t in triangles[drop] for e in range(3)}
    step = {}
    for t in triangles[~drop]:
        for e in range(3):
            a, b = int(t[e]), int(t[(e + 1) % 3])
            if (b, a) in gone:
                step[a] = b
    loop, at = [], next(iter(step))
    while at not in loop:
        loop.append(at)
        at = step[at]
    if len(loop) != len(step):
        raise ValueError(f"the socket leaves {len(step)} rim vertices but one loop holds {len(loop)}")
    return loop


def root_anchor(positions, rim, joint_head):
    """fitPart.findRootAnchor: the joint head moved onto the line through the middle of the hole, at its own
    depth while inside the body (no deeper than the hole's radius), else on the hole's middle."""
    p = positions[rim]
    centre = p.mean(axis=0)
    a, b = np.roll(p, -1, axis=0) - centre, p - centre
    out = np.cross(a, b).sum(axis=0)
    out /= np.linalg.norm(out) or 1
    radius = np.linalg.norm(b, axis=1).mean()
    sunk = min(max(-(np.asarray(joint_head) - centre) @ out, 0), radius)
    return centre - out * sunk


def chain_length(heads):
    """Joint to joint (fitPart.measureChain): the last bone's own length is not in it."""
    heads = np.asarray(heads, float)
    return float(np.linalg.norm(np.diff(heads, axis=0), axis=1).sum())


def selftest():
    # A unit cube (12 triangles) with its top face tagged: the rim is the top's 4 corners; out is +z.
    v = np.array([[x, y, z] for z in (0, 1) for y in (0, 1) for x in (0, 1)], float)
    quads = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    tris = np.array([t for q in quads for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))])
    # A top cap of 4 triangles around a middle vertex, so only the cap's faces are all-tagged.
    v = np.vstack([v, [0.5, 0.5, 1.0]])
    tris = np.array([t for t in tris.tolist() if not set(t) <= {4, 5, 6, 7}] + [[8, 4, 5], [8, 5, 7], [8, 7, 6], [8, 6, 4]])
    tagged = np.zeros(len(v), bool)
    tagged[[4, 5, 6, 7, 8]] = True
    rim = socket_rim(tris, tagged)
    assert sorted(rim) == [4, 5, 6, 7], rim
    inside = root_anchor(v, rim, [0.5, 0.5, 0.8])
    outside = root_anchor(v, rim, [0.9, 0.5, 1.4])
    assert np.allclose(inside, [0.5, 0.5, 0.8]) and np.allclose(outside, [0.5, 0.5, 1.0]), (inside, outside)
    assert abs(chain_length([[0, 0, 0], [3, 4, 0], [3, 4, 2]]) - 7) < 1e-9
    print(json.dumps({"seat_v2": "selftest PASS"}))


if __name__ == "__main__":
    selftest()

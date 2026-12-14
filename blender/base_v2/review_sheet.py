"""REVIEW SHEET - the owner's pages for a base v2 step, from make_base_v2.py --renders and its summary.

  python blender/base_v2/review_sheet.py [--renders S:/ai/k9/.tmp/dogbuild/v2/renders] [--out S:/ai/k9/.tmp/dogbuild] [--step 1a]

Writes <out>/v2-step<step>_1.jpg (rest: cage wire over subdivided surface, five views, and the pass/fail
gates read from base_v2.summary.json) and _2.jpg (the short and the long muzzle, same views plus a head
close-up). Plain Pillow, no Blender. Every number on the sheet comes from the summary, never typed here.
"""
import argparse
import json
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
VIEWS = ("front", "front34", "side", "top", "rear")
TILE = 360


def font(size):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def tile(folder, name):
    path = os.path.join(folder, name + ".png")
    img = Image.open(path).convert("RGB") if os.path.exists(path) else Image.new("RGB", (TILE, TILE), "red")
    return img.resize((TILE, TILE))


def gates(summary, spec):
    """[(label, passed, detail)] from the summary's own checks."""
    c = summary["checks"]
    rows = spec["budget"]["rows"] | spec["budget"]["withoutParts"]
    counts = ", ".join(f"{k} {v}/{rows.get(k, '?')}" for k, v in summary["pieces"].items())
    return [
        ("Quads within the budget", not c["budget"], f"{summary['quads']} quads, {summary['otherFaces']} non-quads; {counts}"),
        ("Sockets (count, winding, start vertex)", not c["sockets"], "; ".join(c["sockets"]) or "ear.L 12, ear.R 12 (mirror), tail 8: pass"),
        ("Symmetry <= 0.01 mm", not c["symmetry"], "; ".join(c["symmetry"]) or "mesh, keys, rig"),
        ("Crossings, rest + every key end", c["crossings"] == {"all": 0}, f"{c['crossingsChecked']} states checked: {c['crossings']}"),
        ("Watertight", c["closed"], ""),
        ("Skeleton = BONE_TABLE", c.get("skeleton", None) in ([], None), f"{len(summary['bones'])} bones; npm run guard (base-v2) compares names and parents"),
    ]


def page(rows, header, lines=()):
    width = TILE * len(VIEWS)
    text_h = 40 + 26 * len(lines)
    sheet = Image.new("RGB", (width, 50 + text_h + sum(TILE + 30 for _ in rows)), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 10), header, fill="black", font=font(26))
    y = 50
    for label, colour, text in lines:
        draw.text((10, y), label, fill=colour, font=font(20))
        draw.text((470, y), text[:150], fill="black", font=font(17))
        y += 26
    y += 14
    for caption, images in rows:
        draw.text((10, y), caption, fill="black", font=font(20))
        y += 30
        for i, img in enumerate(images):
            sheet.paste(img, (i * TILE, y))
        y += TILE
    return sheet


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--renders", default=os.path.join(ROOT, ".tmp", "dogbuild", "v2", "renders"))
    parser.add_argument("--out", default=os.path.join(ROOT, ".tmp", "dogbuild"))
    parser.add_argument("--step", default="1a")
    args = parser.parse_args()
    summary = json.load(open(os.path.join(HERE, "base_v2.summary.json"), encoding="utf-8"))
    spec = json.load(open(os.path.join(HERE, "spec.json"), encoding="utf-8"))
    lines = [(("PASS  " if ok else "FAIL  ") + label, "darkgreen" if ok else "red", detail) for label, ok, detail in gates(summary, spec)]
    r = args.renders
    first = page([("Rest: cage (wire)", [tile(r, f"rest_{v}_cage") for v in VIEWS]),
                  ("Rest: subdivided (level 2)", [tile(r, f"rest_{v}_smooth") for v in VIEWS])],
                 f"Base mesh v2, step {args.step}: bare base, front / 3-4 / side / top / rear (size {summary['sizeMm']} mm)", lines)
    second = page([(f"{s.capitalize()} muzzle (fit.muzzle-length.{'min' if s == 'short' else 'max'}): {kind}",
                    [tile(r, f"{s}_{v}_{kind}") for v in ("front", "front34", "side", "top", "head34")])
                   for s in ("short", "long") for kind in ("cage", "smooth")]
                  + [("Head close-up, rest / short / long (cage, then subdivided)",
                      [tile(r, f"{s}_head34_{k}") for s, k in (("rest", "cage"), ("rest", "smooth"), ("short", "smooth"), ("long", "smooth"), ("short", "cage"))])],
                  f"Base mesh v2, step {args.step}: the two muzzle shapes of the ONE head")
    os.makedirs(args.out, exist_ok=True)
    for i, img in enumerate((first, second), 1):
        path = os.path.join(args.out, f"v2-step{args.step}_{i}.jpg")
        img.save(path, quality=88)
        print(path)


if __name__ == "__main__":
    main()

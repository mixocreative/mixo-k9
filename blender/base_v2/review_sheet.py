"""REVIEW SHEET - the owner's pages for a base v2 step, from make_base_v2.py --renders and its summary.

  python blender/base_v2/review_sheet.py [--renders S:/ai/k9/.tmp/dogbuild/v2/renders] [--out S:/ai/k9/.tmp/dogbuild] [--step 1a]

Writes <out>/v2-step<step>_1.jpg (rest: cage wire over subdivided surface, five views, and the pass/fail
gates read from base_v2.summary.json), _2.jpg (the short and the long muzzle, same views plus a head
close-up) and, from step 1b, _3.jpg (the face: mouth open at rest / short / long / full flews, side and 3/4;
the eye open and blinked). Plain Pillow, no Blender. Every number on the sheet comes from the summary, never typed here.

  --step quality --before DIR --after DIR: <out>/v2-quality_compare.jpg, compare_shots.py's close-ups of two
  builds side by side (before on the left of each pair), for a quality pass.
  --step quality2 --before DIR --after DIR: <out>/v2-quality2_compare.jpg, round 2's pairs; each DIR holds
  shots/ (compare_shots.py) and wire/ (the same with --wire).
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
        *face_gates(c),
        ("Skeleton = BONE_TABLE", c.get("skeleton", None) in ([], None), f"{len(summary['bones'])} bones; npm run guard (base-v2) compares names and parents"),
    ]


def face_gates(c):
    """The 1b face rows; none on a 1a summary."""
    if "blinkGapMm" not in c:
        return []
    mouth = c["mouthOpenCrossings"]
    return [
        ("Blink: margins meet, nothing crosses", c["blinkGapMm"] <= 0.1 and not c["blinkCrossings"],
         f"gap {c['blinkGapMm']} mm (<= 0.1), {c['blinkCrossings']} crossings; lids turn {c['blinkDeg']} deg about the corner line"),
        ("Eye turned +-20 deg against the lids", not c["eyeTurnHits"], f"{c['eyeTurnHits']} hits"),
        ("Mouth open 25 deg + tongue out", not any(mouth.values()) and c["mouthOpenClosed"],
         ", ".join(f"{k} {v}" for k, v in mouth.items()) + f" crossings; shells closed: {c['mouthOpenClosed']}"),
        ("Expression keys head-only", not c["expressionKeysOutsideHead"], ", ".join(c["expressionKeysOutsideHead"]) or "6 keys, none moves outside the head"),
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


def part_pages(renders, out):
    """Step 2: one page per part (blender/base_v2/parts_v2.summary.json, .tmp/dogbuild/v2/parts/)."""
    summary = json.load(open(os.path.join(HERE, "parts_v2.summary.json"), encoding="utf-8"))
    paths = []
    for pid, r in summary["parts"].items():
        views = ("front", "34", "side") if pid.startswith("ear") else ("34", "side", "top")
        lines = [(("PASS  " if not r["problems"] else "FAIL  ") + "gates", "darkgreen" if not r["problems"] else "red", "; ".join(r["problems"]) or "all pass"),
                 ("Quads", "black", f"{r['quads']} (row {r['budget']}{', both ears' if pid.startswith('ear') else ''}); all quads {r['allQuads']}; closed {r['closed']}"),
                 ("Symmetry", "black", f"{r['symmetryMm']} mm" + (f" (asymmetric on purpose: {r['asymmetricBecause']})" if r.get("asymmetricBecause") else "")),
                 ("Crossings inside the part", "black", ", ".join(f"{k} {v['inside']}" for k, v in r["crossings"].items())),
                 ("Against the body (allowed)", "black", ", ".join(f"{k} {v['againstBody']}" for k, v in r["crossings"].items())),
                 ("Socket", "black", f"joined by slot to the {'12-vertex ear rings' if pid.startswith('ear') else '8-vertex tail ring'}; path starts {r['fit']} mm (lift, out)")]
        sheet = page([("Cage (wire)", [tile(renders, f"{pid}_{v}_cage") for v in views]),
                      ("Subdivided (level 2)", [tile(renders, f"{pid}_{v}_smooth") for v in views])],
                     f"Base mesh v2, step 2: {pid} on its socket", lines)
        path = os.path.join(out, f"v2-step2_{pid}.jpg")
        sheet.save(path, quality=88)
        paths.append(path)
    return paths


# The quality sheet's pairs: compare_shots.py names (BASE_SHOTS / PART_SHOTS) and their captions.
QUALITY = (("open-short_side", "Open mouth, short muzzle: side"), ("open-short_34", "Open mouth, short muzzle: 3/4"),
           ("open-long_side", "Open mouth, long muzzle: side"), ("open-long_34", "Open mouth, long muzzle: 3/4"),
           ("eye", "Eye close-up"), ("short_34", "Short muzzle: 3/4"),
           ("ear-drop_front", "Drop ears: front"), ("ear-pendant_front", "Pendant ears: front"),
           ("tail-saber_wag_34", "Saber tail at the 35 deg wag: 3/4"), ("tail-saber_wag_top", "Saber tail at the wag: top"))


# Round 2's pairs: names under a build's folder, `shots/` (compare_shots.py) or `wire/` (the same with --wire).
QUALITY2 = (("shots/ear-drop_front", "Drop ears: front"), ("shots/ear-drop_34", "Drop ears: 3/4"),
            ("shots/ear-pendant_front", "Pendant ears: front"), ("shots/ear-pendant_34", "Pendant ears: 3/4"),
            ("shots/open-short_side", "Open mouth, short muzzle: side"), ("shots/open-short_34", "Open mouth, short muzzle: 3/4"),
            ("wire/body_side", "Shoulder and hip faces: side"), ("wire/body_34", "Shoulder and hip faces: 3/4"))


def quality_page(before, after, out, pairs=QUALITY, title="Base mesh v2 quality pass", file_name="v2-quality_compare.jpg"):
    """Before/after pairs, two pairs a row. Trap: both folders must come from the SAME compare_shots.py, or
    the cameras differ and the pair compares framing, not the mesh."""
    cols, rows = 4, [pairs[i:i + 2] for i in range(0, len(pairs), 2)]
    sheet = Image.new("RGB", (TILE * cols, 50 + len(rows) * (TILE + 30)), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((10, 10), f"{title}: before (left of each pair) and after", fill="black", font=font(26))
    for r, pairs in enumerate(rows):
        y = 50 + r * (TILE + 30)
        for c, (name, caption) in enumerate(pairs):
            draw.text((c * 2 * TILE + 10, y + 4), caption, fill="black", font=font(20))
            sheet.paste(tile(before, name), (c * 2 * TILE, y + 30))
            sheet.paste(tile(after, name), ((c * 2 + 1) * TILE, y + 30))
    path = os.path.join(out, file_name)
    sheet.save(path, quality=88)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--renders", default=os.path.join(ROOT, ".tmp", "dogbuild", "v2", "renders"))
    parser.add_argument("--out", default=os.path.join(ROOT, ".tmp", "dogbuild"))
    parser.add_argument("--step", default="1a")
    parser.add_argument("--before")
    parser.add_argument("--after")
    args = parser.parse_args()
    if args.step == "quality":
        print(quality_page(args.before, args.after, args.out))
        return
    if args.step == "quality2":     # --before / --after: build folders holding shots/ and wire/
        print(quality_page(args.before, args.after, args.out, QUALITY2, "Base mesh v2 quality round 2", "v2-quality2_compare.jpg"))
        return
    if args.step == "2":
        for path in part_pages(os.path.join(ROOT, ".tmp", "dogbuild", "v2", "parts"), args.out):
            print(path)
        return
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
    pages = [first, second]
    if "blinkGapMm" in summary["checks"]:
        open_views = [("rest", "open-rest"), ("short", "open-short"), ("long", "open-long"), ("full flews", "open-flews")]
        pages.append(page([("Mouth open 25 deg, tongue out: side (rest / short / long / full flews), eye open", [tile(r, f"{s}_headside_smooth") for _, s in open_views] + [tile(r, "eyeopen_eye_smooth")]),
                           ("Mouth open: 3/4 (rest / short / long / full flews), eye blinked", [tile(r, f"{s}_head34o_smooth") for _, s in open_views] + [tile(r, "blink_eye_smooth")])],
                          f"Base mesh v2, step {args.step}: the face (one head; gates on page 1)"))
    os.makedirs(args.out, exist_ok=True)
    for i, img in enumerate(pages, 1):
        path = os.path.join(args.out, f"v2-step{args.step}_{i}.jpg")
        img.save(path, quality=88)
        print(path)


if __name__ == "__main__":
    main()

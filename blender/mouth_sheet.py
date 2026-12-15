"""MOUTH SHEET - tiles mouth_from_cut.py's shots into one picture (Pillow, no Blender).
  python blender/mouth_sheet.py <shots dir> <out.jpg> <tag> [<tag> ...]
One row per tag (a dog); columns: front closed, front open, 3/4 closed, 3/4 open (the jaw open 25 deg)."""
import os
import sys

from PIL import Image, ImageDraw

COLUMNS = ("front_closed", "front_open", "q34_closed", "q34_open")


def main(folder, out, tags):
    rows = [[Image.open(os.path.join(folder, f"{t}_{c}.png")).convert("RGB") for c in COLUMNS] for t in tags]
    w, h = rows[0][0].size
    sheet = Image.new("RGB", (w * len(COLUMNS), h * len(tags)), "white")
    draw = ImageDraw.Draw(sheet)
    for r, (tag, row) in enumerate(zip(tags, rows)):
        for c, (name, im) in enumerate(zip(COLUMNS, row)):
            sheet.paste(im, (c * w, r * h))
            draw.text((c * w + 8, r * h + 6), f"{tag} {name.replace('_', ' ')}", fill=(0, 0, 0))
    sheet.save(out, quality=90)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])

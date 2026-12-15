"""LID SHEET - the R3a review sheet: each dog's left-eye close-ups at open, half, closed and the eye turned out and in.
Plain Python + Pillow, no Blender. rig_face_head.py --shots writes <tag>_<state>.png; this tiles them.
Run:  python lid_sheet.py <shots dir> <out.jpg> <tag> [<tag> ...]
"""
import os
import sys

from PIL import Image, ImageDraw

STATES = ("open", "half", "closed", "out", "in")


def main(folder, out, tags):
    tiles = [[Image.open(os.path.join(folder, f"{t}_{s}.png")).convert("RGB") for s in STATES] for t in tags]
    w, h = tiles[0][0].size
    sheet = Image.new("RGB", (w * len(STATES), (h + 22) * len(tags)), "white")
    draw = ImageDraw.Draw(sheet)
    for r, (tag, row) in enumerate(zip(tags, tiles)):
        for c, (state, im) in enumerate(zip(STATES, row)):
            sheet.paste(im, (c * w, r * (h + 22) + 22))
            draw.text((c * w + 6, r * (h + 22) + 5), f"{tag}  {state}" + ("  (eye turned 20 deg)" if state in ("out", "in") else ""), fill="black")
    sheet.save(out, quality=88)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])

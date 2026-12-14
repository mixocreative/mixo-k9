"""EMBED TEXT - puts the dog file's own instructions and tool INSIDE dogs.blend, so the file can be
exported by a person who has nothing but the file and Blender.

  blender -b --factory-startup blender/placeholder/dogs.blend --python blender/embed_text.py

Writes two Text blocks (Scripting tab > Text Editor > the dropdown) and saves the file:
  README_K9     a copy of blender/MANUAL-EXPORT.md
  k9_panel.py   a copy of blender/k9_panel.py: open it, press Run, and the K9 tab is in the N sidebar
Trap: they are COPIES. Run this again after editing either file in the repo, or the .blend teaches
the old way. The first line of each block says when it was copied and from where.
Trap: it saves the open .blend. Never run it while Blender has the same file open with unsaved work.
"""
import datetime
import os
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
BLOCKS = {"README_K9": ("MANUAL-EXPORT.md", "<!-- {} -->\n"), "k9_panel.py": ("k9_panel.py", "# {}\n")}

for name, (source, stamp) in BLOCKS.items():
    with open(os.path.join(HERE, source), encoding="utf-8") as f:
        body = f.read()
    text = bpy.data.texts.get(name) or bpy.data.texts.new(name)
    text.clear()
    text.write(stamp.format(f"Copied from blender/{source} on {datetime.date.today()} by blender/embed_text.py. Edit the repo file, not this copy.") + body)
    text.use_fake_user = True                                 # a Text block nobody uses is dropped on save without this
for attempt in range(6):                                     # Windows may hold the 300 MB file for a moment (scanner, indexer): try again
    try:
        bpy.ops.wm.save_mainfile()
        break
    except RuntimeError:
        if attempt == 5:
            raise
        time.sleep(5)
print(f"K9 EMBED: {', '.join(BLOCKS)} written into {bpy.data.filepath}")

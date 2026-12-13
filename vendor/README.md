# vendor/ - files copied from the owner's skills, pinned by hash

`skill-pins.json` names each skill, its commit, and the sha256 of every copied file, wherever the copy lives
(the style files are copied into `src/ui/`). The `skill-pins` guard fails if a copy differs.

| File | Job |
| --- | --- |
| skill-pins.json | the pins: skill, commit, source file, copy path, sha256 |
| human-code/commits-check.mjs | builds every unpushed commit on its own |
| human-code/folder-maps.mjs | lists folders past 20 files with no README |

Trap: never edit a copy. To update: change the skill, copy the file at the new commit
(`git -C <skill> show <commit>:<file> > <copy>`), and put the new commit and hash here in the same commit.
`.gitattributes` forces LF so the bytes match on Windows.

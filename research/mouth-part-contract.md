# The hand-made mouth: what a person delivers, and what the scripts then do

Owner, 2026-12-15: "model all dogs mouth closed and human do the mouth. But make sure u know how to texture them
and knows how to rig." DECISIONS D-MOUTH-1. Each dog's head is scripted with its mouth CLOSED (R1 + R2 eyes only);
one mouth is modelled by a person and then fitted, coloured and rigged on every dog by script.

## The short path (owner, 2026-12-15: "If I only model the mouth opening like cut the mouth where it open borders can u do the rest")

The person only cuts the opening. Open the closed head the scripts give, turn on X-mirror, select the faces inside
where the lips part (corner to corner), and delete them. That hole's border is the lip line, one closed loop of
edges. Change nothing else. The scripts then build everything below from that loop: two inward lip loops (the roll),
the closed cavity and the tongue (`face_cut.py` rings), the groups, the jaw rig and the colour. The full delivery
below is only needed if the scripted inside does not satisfy.

**The command to run after the cut** (script `blender/mouth_from_cut.py`, 2026-12-16; Blender 5.2). Save the cut as a .blend that still
holds `<Breed>_r2` (the head with the hole) and `<Breed>_rig`, then:

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup <cut>.blend --python blender/mouth_from_cut.py -- "<Breed>" --out <mouth>.blend --shots <dir>

It stops with a clear message if the head has 0 or 2+ holes or the hole is not mirror-symmetric. It writes `<mouth>.blend` (the mouth, a
separate `tongue` object, the four `mouth.*` groups, the jaw and tongue bones, the `Col` colours) and prints one `MOUTH {...}` line of
gates; exit code 1 when one fails (the file is still saved). `blender/sim_mouth_cut.py` makes a stand-in cut to try it on, and
`blender/mouth_sheet.py` tiles the `--shots` pictures. Rules: `blender/mouth_geometry.py`. Known limit: a ragged border (a cut through
the French Bulldog's dense front, 70+ border vertices) folds the lip rolls; cut along whole face rows.

## What the person delivers in full (one file, the French Bulldog first)

- A `.blend` with the French Bulldog head from `.tmp/dogbuild/r2/french-bulldog_r2e.blend` (eyes cut, mouth closed),
  edited in place: the muzzle opened along the lip line, the mouth modelled inside it. mm, +Y up, facing +Z
  (glTF frame), as the file comes. Apply no transforms and add no modifiers except the existing Multires.
- All quads. Keep the head's mirror: model with X-mirror on so the left matches the right exactly.
- **Lips:** one closed edge loop round the opening (the lip line), plus at least two more loops on each lip
  (an outer roll and an inner roll), so the lips fold inward and nothing shows a raw edge.
- **Cavity:** closed and inside the skin, from the inner lip loop to a throat ring well behind the last teeth.
  Palate on top, floor below. Never a hole through to the neck.
- **Tongue:** its own closed mesh (a separate object named `tongue`), resting on the floor, not touching the palate.
- **Teeth:** optional. If present, each tooth or each arch is its own closed object (`teeth.upper`, `teeth.lower`).
- **Vertex groups** (names exact, lower case), so the scripts need not guess:
  `mouth.lip.upper`, `mouth.lip.lower`, `mouth.cavity.palate`, `mouth.cavity.floor`. Paint each at weight 1 over
  its faces. The corner vertices belong to both lips.
- Leave the eyes, ears and the rest of the head as they are. The scripts compare the result against the input and
  will reject a file whose other parts moved by more than 0.1 mm.

## What the scripts do with it

1. **Recognise.** The lip loop is the boundary between the two lip groups (or, if they are missing, the shortest
   closed loop whose faces lead inward to a closed cavity). The cavity is the faces whose normals point into the head.
   The tongue and teeth are found by object name. If something is missing, the script stops and names it.
2. **Rig** (the same bones for every dog, D-FACE-1, `blender/base_v2/face_rig_v2.py`):
   - The `jaw` bone hinges on the line through both mouth corners, behind them at the jaw joint.
   - The lower lip, floor and chin take jaw weight from `jaw_reach`: full ahead of the corner-to-hinge line, eased
     to 0 over 20 mm. The two back palate rings take 0.2 and 0.45 of the floor's weight (`THROAT`).
   - The tongue blends between the jaw and the tongue chain.
   - Gates, as base v2 uses them: the mouth opens 25° with 0 crossings, 0 tongue vertices outside the skin, and the
     blink and eye-turn gates unchanged.
3. **Colour** (the `Col` attribute, exported as COLOR_0, one matte non-metallic material, as every shipped breed has):
   - The lips' outer roll takes the nose and lip pigment, dark by default and per breed from the photo.
   - The cavity takes gum pink, the tongue tongue pink, and the teeth ivory.
   - The coat painter (`src/engine/colour/`) paints the skin only. The mouth groups are kept out of it, the way
     eyes and nose are today.
4. **Carry to every dog.** The mouth region is cut out of the French Bulldog head by its groups and fitted into each
   dog's closed head along that dog's own lip line (from the photo and the raw target), with the same loop counts.
   Every dog then shares the mouth's vertex order and the same rig. Gates are run per dog.

## Not settled yet

- Whether one hand-made mouth can stretch from a French Bulldog to a long muzzle (Greyhound), or a second,
  long-muzzle mouth is needed. Decide after the Labrador fit.
- Teeth in the print: small teeth are under the print rule at 80 mm. They may be colour only (3MF/GLB), not geometry.

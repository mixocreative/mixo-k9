# Raw Hunyuan3D outputs

Every file here is the **unmodified** Hunyuan3D output (trimesh GLB, Hunyuan's own frame and scale). Renders `<file minus .glb>_<view>.png` use the same transform as the cleaned meshes (rotate, drop to Z=0, scale) and the same cameras as `../renders/`, but no cleanup: what you see is what the model made. Cleaned results are `../<breed>_hunyuan.glb`.

Size rule: the raw GLBs total well over 150 MB, so only the Labrador raw GLB is committed; the rest stay on disk at `S:\ai\k9\blender\reference\raw\`. Every render is committed.

| file | model | image | seed | resolution (octree) | time | triangles | glb size | verdict |
|---|---|---|---|---|---|---|---|---|
| hy2.0-labrador-seed1234-oct512.glb | 2.0 | labrador.png | 1234 | 512 | 479.4 s | 627,036 | 11 MB | good: broad head, otter tail, four separated legs; chest a little narrow from a side-only image. CHOSEN |
| hy2.0-golden-retriever-seed1234.glb | 2.0 | golden-retriever.png | 1234 | 384 | 58.6 s | 402,616 | 7 MB | good: four legs; feathering is lumpy noise; hind hock a little stubby. CHOSEN |
| hy2.0-german-shepherd-seed1234.glb | 2.0 | german-shepherd.png | 1234 | 384 | 58.6 s | 365,452 | 7 MB | good: erect ears, four legs; slightly fox-like thin body. CHOSEN |
| hy2.0-french-bulldog-seed1234.glb | 2.0 | french-bulldog.png | 1234 | 384 | 58.4 s | 529,796 | 10 MB | usable: an extra ear spike behind the left ear (far ear doubled); retry pending. CHOSEN |
| hy2.0-pug-seed1234.glb | 2.0 | pug.png | 1234 | 384 | 58.4 s | 627,532 | 11 MB | good: curled tail, wrinkles, four legs. CHOSEN |

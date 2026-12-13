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
| hy2.0-dachshund-seed1234.glb | 2.0 | dachshund.png | 1234 | 384 | 59.3 s | 315,328 | 6 MB | good: long low body, drop ears, four legs. CHOSEN |
| hy2.0-chihuahua-seed1234.glb | 2.0 | chihuahua.png | 1234 | 384 | 60.1 s | 513,024 | 9 MB | good: apple head, big ears, four legs; whisker/tail-tip geometry noisy. CHOSEN |
| hy2.0-toy-poodle-seed1234.glb | 2.0 | toy-poodle.png | 1234 | 384 | 59.0 s | 536,800 | 10 MB | good: clipped coat, four legs; leg and tail ring ripples are coat-clip noise, smooth them in the cage. CHOSEN |
| hy2.0-pomeranian-seed1234.glb | 2.0 | pomeranian.png | 1234 | 384 | 69.7 s | 1,111,600 | 20 MB | usable: fluff body, four short legs; coat is noisy lumps and the first renders crop the paws (camera bug, fixed); silhouette only. CHOSEN |
| hy2.0-shih-tzu-seed1234.glb | 2.0 | shih-tzu.png | 1234 | 384 | 59.4 s | 726,532 | 13 MB | usable: four legs, face ok; the curled tail is a hollow loop and the coat is lumpy. CHOSEN |
| hy2.0-beagle-seed1234.glb | 2.0 | beagle.png | 1234 | 384 | 62.0 s | 498,340 | 9 MB | good: hound head, drop ears, tail up, four legs. CHOSEN |
| hy2.0-corgi-seed1234.glb | 2.0 | corgi.png | 1234 | 384 | 58.4 s | 519,948 | 9 MB | good: erect ears, long body, short legs, no tail (docked image). CHOSEN |

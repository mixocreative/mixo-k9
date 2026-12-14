# Raw Hunyuan3D outputs

Every file here is the **unmodified** Hunyuan3D output (trimesh GLB, Hunyuan's own frame and scale). Renders `<file minus .glb>_<view>.png` use the same transform as the cleaned meshes (rotate, drop to Z=0, scale) and the same cameras as `../renders/`, but no cleanup: what you see is what the model made. Cleaned results are `../<breed>_hunyuan.glb`.

Size rule: the raw GLBs total well over 150 MB, so only the two Labrador raw GLBs (2.0 and 2.1, the comparison) are committed; the rest stay on disk at `S:\ai\k9\blender\reference\raw\`. Every render is committed.

| file | model | image | seed | resolution (octree) | time | triangles | glb size | verdict |
|---|---|---|---|---|---|---|---|---|
| hy2.0-labrador-seed1234-oct512.glb | 2.0 | labrador.png | 1234 | 512 | 479.4 s | 627,036 | 11 MB | good: broad head, otter tail, four separated legs; chest a little narrow from a side-only image. Runner-up to 2.1 |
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
| hy2.0-border-collie-seed1234.glb | 2.0 | border-collie.png | 1234 | 384 | 58.7 s | 435,226 | 8 MB | good: semi-prick ears, feathered tail, four legs. CHOSEN |
| hy2.0-cocker-spaniel-seed1234.glb | 2.0 | cocker-spaniel.png | 1234 | 384 | 59.5 s | 432,016 | 8 MB | good: long ears, feathered legs, four legs. CHOSEN |
| hy2.0-boxer-seed1234.glb | 2.0 | boxer.png | 1234 | 384 | 210.1 s | 347,136 | 6 MB | good: boxer muzzle, drop ears (image has natural ears), long tail (image). CHOSEN |
| hy2.0-great-dane-seed1234.glb | 2.0 | great-dane.png | 1234 | 384 | 77.5 s | 424,152 | 8 MB | good: tall, deep chest, four legs; front legs close together in the front view. CHOSEN |
| hy2.0-yorkshire-terrier-seed1234.glb | 2.0 | yorkshire-terrier.png | 1234 | 384 | 59.8 s | 504,780 | 9 MB | weak but faithful to the image: the Codex image has no tail and a blunt face, so the mesh has no tail, a bulldog-like muzzle and a spiky topknot; needs a better image to improve. CHOSEN (no better try made) |
| hy2.0-miniature-schnauzer-seed1234.glb | 2.0 | miniature-schnauzer.png | 1234 | 384 | 60.3 s | 496,588 | 9 MB | usable: four legs (thick, close together), folded ears are flat flaps, docked tail. CHOSEN |
| hy2.0-shiba-inu-seed1234.glb | 2.0 | shiba-inu.png | 1234 | 384 | 72.1 s | 632,284 | 11 MB | good: curled tail, erect ears, four legs; tail fur is lumpy. CHOSEN |
| hy2.0-bernese-seed1234.glb | 2.0 | bernese.png | 1234 | 384 | 59.8 s | 489,296 | 9 MB | good: four legs, plume tail; coat lumpy. CHOSEN |
| hy2.0-maltese-seed1234.glb | 2.0 | maltese.png | 1234 | 384 | 59.9 s | 696,878 | 13 MB | usable: four legs; tail is a hollow loop and the coat is lumpy. CHOSEN |
| hy2.0-greyhound-seed1234.glb | 2.0 | greyhound.png | 1234 | 384 | 63.3 s | 346,868 | 6 MB | good: narrow head, deep chest, tucked waist, four legs. CHOSEN |
| hy2.1-labrador-seed1234.glb | 2.1 | labrador.png | 1234 | 384 | 1234.8 s | 369,032 | 7 MB | best of the two: deeper, wider chest and heavier head, tail and four legs as good. 1235 s only because the GPU was shared. CHOSEN for labrador_hunyuan.glb |
| hy2mv-beagle-seed1234.glb | 2mv | beagle/front.png + side.png (as left) + rear.png | 1234 | 380 | 76.9 s | 526,648 | 9 MB | multi-view run; cleaned as beagle_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-border-collie-seed1234.glb | 2mv | border-collie/front.png + side.png (as left) + rear.png | 1234 | 380 | 79.1 s | 472,744 | 9 MB | multi-view run; cleaned as border-collie_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-boxer-seed1234.glb | 2mv | boxer/front.png + side.png (as left) + rear.png | 1234 | 380 | 81.0 s | 440,908 | 8 MB | multi-view run; cleaned as boxer_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-chihuahua-seed1234.glb | 2mv | chihuahua/front.png + side.png (as left) + rear.png | 1234 | 380 | 80.6 s | 548,194 | 10 MB | multi-view run; cleaned as chihuahua_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-cocker-spaniel-seed1234.glb | 2mv | cocker-spaniel/front.png + side.png (as left) + rear.png | 1234 | 380 | 79.9 s | 494,948 | 9 MB | multi-view run; cleaned as cocker-spaniel_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-corgi-seed1234.glb | 2mv | corgi/front.png + side.png (as left) + rear.png | 1234 | 380 | 80.3 s | 631,092 | 11 MB | multi-view run; cleaned as corgi_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-dachshund-seed1234.glb | 2mv | dachshund/front.png + side.png (as left) + rear.png | 1234 | 380 | 79.9 s | 354,180 | 6 MB | multi-view run; cleaned as dachshund_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-german-shepherd-seed1234.glb | 2mv | german-shepherd/front.png + side.png (as left) + rear.png | 1234 | 380 | 85.7 s | 410,744 | 7 MB | multi-view run; cleaned as german-shepherd_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-golden-retriever-seed1234.glb | 2mv | golden-retriever/front.png + side.png (as left) + rear.png | 1234 | 380 | 81.0 s | 479,784 | 9 MB | multi-view run; cleaned as golden-retriever_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-labrador-seed1234.glb | 2mv | labrador/front.png + side.png (as left) + rear.png | 1234 | 380 | 85.8 s | 382,080 | 7 MB | multi-view run; cleaned as labrador_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-pomeranian-seed1234.glb | 2mv | pomeranian/front.png + side.png (as left) + rear.png | 1234 | 380 | 78.0 s | 1,405,140 | 25 MB | multi-view run; cleaned as pomeranian_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-pug-seed1234.glb | 2mv | pug/front.png + side.png (as left) + rear.png | 1234 | 380 | 82.9 s | 685,960 | 12 MB | multi-view run; cleaned as pug_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-shih-tzu-seed1234.glb | 2mv | shih-tzu/front.png + side.png (as left) + rear.png | 1234 | 380 | 88.5 s | 755,842 | 14 MB | multi-view run; cleaned as shih-tzu_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |
| hy2mv-toy-poodle-seed1234.glb | 2mv | toy-poodle/front.png + side.png (as left) + rear.png | 1234 | 380 | 79.6 s | 602,740 | 11 MB | multi-view run; cleaned as toy-poodle_mv_hunyuan.glb with --rot 0,0,0 (length on Z); not a pick, see the mv-compare sheets |

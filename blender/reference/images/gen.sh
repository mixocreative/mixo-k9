#!/bin/bash
# Generates one side-view studio image per breed (images/<id>/side.png, the Hunyuan input) with Codex image generation, skipping files that exist.
cd "$(dirname "$0")"
while IFS='|' read -r id desc; do
  mkdir -p "$id"; [ -f "$id/side.png" ] && continue
  timeout 900 codex exec --skip-git-repo-check -s workspace-write "Use your image generation tool to create ONE photorealistic studio photograph and save it as $id/side.png in the current folder: an AKC breed-standard adult $desc. True side profile, exactly 90 degrees, facing left, standing in a show stack, head level, mouth closed, all four legs fully visible and clearly separated, full body with margin around it, plain seamless light-grey background, soft even studio light, no collar, no people, no text. Do nothing else. Print the saved file path." < /dev/null > "$id/log-side.txt" 2>&1
  echo "$id: $([ -f $id/side.png ] && echo ok || echo FAILED)" >> progress-side.txt
done < breeds.txt
echo DONE >> progress-side.txt

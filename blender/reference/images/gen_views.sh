#!/bin/bash
# Sculpting reference set: 8 views per breed with Codex image generation, all of the SAME dog.
# Why the side image goes in with -i: generated separately, each view would be a different dog (other
# markings, other proportions), which is worse than no reference. Every view lands in <id>/ beside side.png.
# Skips files that exist, so it can be stopped and run again. Order: the 6 comparison breeds first.
#   bash gen_views.sh            all breeds        bash gen_views.sh pug    one breed
cd "$(dirname "$0")"
VIEWS=(
  "front|exactly from the front at the dog's chest height, facing the camera: chest width, stance, facial proportions"
  "rear|exactly from behind at hip height: pelvis, hind legs, tail attachment"
  "top|straight down from directly above the dog: skull width, rib cage, waist"
  "front-34|front three-quarter view, 45 degrees between front and side: facial depth, muzzle, shoulders"
  "rear-34|rear three-quarter view, exactly 45 degrees between rear and side, the rump nearest the camera: haunches and musculature"
  "head-front|close-up of the head exactly from the front, filling the frame: eyes, nose, mouth, ears"
  "head-34|close-up of the HEAD AND NECK ONLY at three-quarter view (45 degrees), the head filling the frame, no body or legs: facial anatomy and expression"
)
FIRST="labrador french-bulldog dachshund pug german-shepherd pomeranian"
ALL="$FIRST $(cut -d'|' -f1 breeds.txt | grep -v -x -e labrador -e french-bulldog -e dachshund -e pug -e german-shepherd -e pomeranian | tr '\n' ' ')"
for id in ${1:-$ALL}; do
  [ -f "$id/side.png" ] || { echo "$(date +%H:%M) $id: no side.png (run gen.sh first)" >> progress-views.txt; continue; }
  for v in "${VIEWS[@]}"; do
    name="${v%%|*}"; how="${v#*|}"
    [ -f "$id/$name.png" ] && continue
    # Trap: -i takes several files, so it must come AFTER the prompt or it swallows the prompt as an image.
    # A usage limit is waited out (Codex prints "try again at 5:55 PM" or "try again at Dec 15th, 2026 3:58 AM") and the same view retried.
    while :; do
    timeout 900 codex exec --skip-git-repo-check -s workspace-write \
      "The attached image is a side view of one specific dog. Use your image generation tool to create ONE photorealistic studio photograph of THE SAME dog (same breed, same coat colour and markings, same proportions, same ears and tail; the tail in its natural place behind the dog, never between the legs) and save it as $id/$name.png in the current folder. Camera: $how. Standing naturally in a show stack, head level, mouth closed, all four legs visible where the view allows, plain seamless light-grey background, soft even studio light, no collar, no people, no text, orthographic-looking (long lens, little perspective). Do nothing else. Print the saved file path." \
      -i "$id/side.png" < /dev/null > "$id/log-$name.txt" 2>&1
    at=$(grep -o 'try again at [^.]*[AP]M' "$id/log-$name.txt" | head -1 | sed -E 's/try again at //; s/([0-9])(st|nd|rd|th),/\1/')
    [ -z "$at" ] && break
    echo "$(date +%H:%M) usage limit; waiting until $at" >> progress-views.txt
    t=$(date -d "$at" +%s); [ "$t" -le "$(date +%s)" ] && t=$(( t + 86400 ))   # a reset after midnight
    until [ "$(date +%s)" -ge $(( t + 60 )) ]; do sleep 60; done
    done
    echo "$(date +%H:%M) $id/$name: $([ -f $id/$name.png ] && echo ok || echo FAILED)" >> progress-views.txt
  done
done
echo "$(date +%H:%M) DONE" >> progress-views.txt

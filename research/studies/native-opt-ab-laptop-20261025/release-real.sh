#!/usr/bin/env bash
# REMOVE WHEN: the native-opt-ab-laptop study is finished. release-real.sh (2026-10-31): the release step start_stage1.sh describes, for images built by build/02-arm.sh:
# prep.sh (pins every image in img/IMAGES.sha256), img/READY, a dry run on the REAL per-arm images (dry-real.sh: toy shapes, cores 14,15, untimed), its gate, a check that
# every arm ran its own image directory, and only then removes the timed study's skip marker. Any failure removes img/READY again and keeps the marker.
# Why: on 2026-10-31 01:01 the queue line ran prep + the shipped-only dry run (every arm on img/A) + its gate and removed the marker; no B/C/Z image had been loaded once.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
SK=$H/../laptop-night-queue-20261022/skip/native-opt-ab-laptop-20261025@ab
undo() { rm -f "$IMG/READY"; echo "release-real: $1; img/READY removed, skip marker kept"; exit 1; }
bash "$H/prep.sh" > "$H/prep-real.log" 2>&1 || undo "prep.sh failed (prep-real.log)"
for a in $(active_arms | grep -o .); do [ -s "$IMG/$a/libarcadedb.so" ] || undo "no image for arm $a"; done
touch "$IMG/READY"
bash "$H/dry-real.sh" > "$H/dry-real.log" 2>&1 || undo "dry-real.sh failed (dry-real.log)"
bash "$H/dry-gate.sh" dry-real/ab || undo "dry gate failed on the real images"
for a in $(active_arms | grep -o .); do grep -q "^  $a  $IMG/$a " "$H/dry-real/arms.txt" || undo "arm $a did not run $IMG/$a (dry-real/arms.txt)"; done
[ "$(grep -E '^  [A-Z]  ' "$H/dry-real/arms.txt" | awk '{print $NF}' | sort -u | wc -l)" -ge 3 ] || undo "fewer than 3 distinct image sha256 in dry-real/arms.txt"
rm -f "$SK" && echo "release-real: images pinned and READY, dry run on the real images passed, skip marker removed"

#!/usr/bin/env bash
# REMOVE WHEN: the vectorapi-native-ab-laptop study is finished. release.sh: the release step of the timed study (CORES.md "Releasing a timed study (2026-10-31)"). prep.sh (pins the four distinct images in $IMG/IMAGES.sha256; exit 1 while the H1 image does not exist),
# $IMG/READY, the dry run on the REAL per-arm images (dry.sh: toy shapes, cores 14,15, untimed; FULL=1 adds the full-shape phase), dry-gate.sh (CHECK ok, lib_ok, one image sha256 per arm, the provider class per arm), a second check of the arms record
# (dry/arms.txt: every arm's line names $IMG/<arm>, four distinct sha256 among A B C D, Z = A), and only THEN the removal of the skip marker. Any failure removes $IMG/READY again and keeps the marker. Started through quiet_build (see dry.sh).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
SK=$H/../laptop-night-queue-20261022/skip/vectorapi-native-ab-laptop-20261031@ab
undo() { rm -f "$IMG/READY"; echo "release: $1; $IMG/READY removed, skip marker kept"; exit 1; }
bash "$H/prep.sh" > "$H/prep.log" 2>&1 || undo "prep.sh failed ($(tail -n 1 "$H/prep.log"))"
for a in $ARMS_ALL; do [ -s "$(arm_lib "$a")" ] || undo "no image for arm $a"; done
touch "$IMG/READY"
bash "$H/dry.sh" > "$H/dry.log" 2>&1 || undo "dry.sh failed (dry.log)"
bash "$H/dry-gate.sh" dry/ab || undo "dry gate failed on the real images"
for a in $ARMS_ALL; do grep -q "^  $a  $IMG/$a " "$H/dry/arms.txt" || undo "arm $a did not run $IMG/$a (dry/arms.txt)"; done
[ "$(grep -E '^  [A-Z]  ' "$H/dry/arms.txt" | awk '{print $NF}' | sort -u | wc -l)" = 4 ] || undo "dry/arms.txt does not show exactly 4 distinct image sha256 (A B C D; Z = A)"
rm -f "$SK" && echo "release: four distinct images pinned and READY, dry run on the real images passed, skip marker removed"

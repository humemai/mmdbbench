#!/usr/bin/env bash
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': arm set A Z O (the loops read env.sh active_arms; only these comments changed).
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. release-real.sh: the release step (modelled on ../native-opt-ab-laptop-20261025/release-real.sh): prep.sh (pins every image in img/IMAGES.sha256), img/READY, the dry run on the REAL
# per-arm images (dry-real.sh), its gate, a check on dry-real/arms.txt that every arm ran its own image directory AND that the version string recorded for it names the expected provider and GC (A, Z: GraalVM CE 25.4.4.1.1, serial gc;
# O: Oracle GraalVM 25.0.4, serial gc), that A and Z are the same binary and every other arm a different one; only then the timed study's skip marker is removed. Any failure removes img/READY and keeps the marker.
# Queue (MEASURE 1, NEED_GB 4, JOB_MEM_GB 6, cores 14,15): cd <this folder> && bash release-real.sh > release-real.log 2>&1
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
SK=$H/../laptop-night-queue-20261022/skip/oracle-graalvm-eval-laptop-20261101@ab
undo() { rm -f "$IMG/READY"; echo "release-real: $1; img/READY removed, skip marker kept"; exit 1; }
[ -e "$SK" ] || echo "release-real: note: no skip marker $SK (already released or never armed)"
bash "$H/prep.sh" > "$H/prep-real.log" 2>&1 || undo "prep.sh failed (prep-real.log)"
for a in $(active_arms | grep -o .); do [ -s "$IMG/$a/libarcadedb.so" ] || undo "no image for arm $a"; done
touch "$IMG/READY"
bash "$H/dry-real.sh" > "$H/dry-real.log" 2>&1 || undo "dry-real.sh failed (dry-real.log)"
bash "$H/dry-gate.sh" dry-real/ab || undo "dry gate failed on the real images"
n=0
for a in $(active_arms | grep -o .); do
  n=$((n + 1)); line=$(grep "^  $a  $IMG/$a " "$H/dry-real/arms.txt") || undo "arm $a did not run $IMG/$a (dry-real/arms.txt)"
  IFS='|' read -r want_prov want_gc <<< "$(arm_expect "$a")"
  ver=$(printf '%s' "$line" | sed -n 's/.*  ver \(.*\)  [0-9a-f]\{64\}$/\1/p')   # only the version string read from the image, not the flags text
  printf '%s' "$ver" | grep -q -F "$want_prov" && printf '%s' "$ver" | grep -qi -F "$want_gc" || undo "arm $a: version string '$ver' in the arms record does not show '$want_prov' / '$want_gc'"
done
[ "$(grep -E '^  [A-Z]  ' "$H/dry-real/arms.txt" | awk '{print $NF}' | sort -u | wc -l)" = "$((n - 1))" ] || undo "expected $((n - 1)) distinct image sha256 in dry-real/arms.txt (A and Z identical, every other arm different)"
[ "$(grep -E '^  [AZ]  ' "$H/dry-real/arms.txt" | awk '{print $NF}' | sort -u | wc -l)" = 1 ] || undo "A and Z are not the same binary"
rm -f "$SK" && echo "release-real: images pinned and READY, dry run on the real images passed (arms $(active_arms)), skip marker removed"

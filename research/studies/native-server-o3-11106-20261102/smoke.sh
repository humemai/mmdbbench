#!/usr/bin/env bash
# REMOVE WHEN: the native-server-o3-11106 study is finished. smoke.sh: the untimed dry run of run_ab.sh on the two built images (MEASURE-QUEUE line after build.sh A
# and B): rounds 0..1 (4 runs, about 5 min), NIGHT_DRY=1 (no gates, no timing claims), containers on 14,15, client on 12,13, a throwaway lock, output in smoke/.
# On success (exit 0, every run with all its CHECK ok lines) it deletes the timed queue's skip marker of this study, so the timed A/B runs next in queue order;
# on failure the marker stays and the reason is printed. Exit 0 = SMOKE-OK.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/version.conf"
SKIPF=$H/../laptop-night-queue-20261022/skip/$(basename "$H")@ab
rm -rf "$H/smoke"
NIGHT_DRY=1 OUT=smoke CPUS=14,15 HELPERS=12,13 ROUNDS=1 MAXR=1 NIGHT_LOCK="$WORK/smoke.lock" NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CACHE="$WORK/cache" \
  bash "$H/run_ab.sh"; rc=$?
[ "$rc" = 0 ] || { echo "SMOKE-FAIL run_ab.sh rc=$rc (skip marker kept)"; exit 1; }
for f in "$H"/smoke/A.0.txt "$H"/smoke/B.0.txt "$H"/smoke/A.1.txt "$H"/smoke/B.1.txt; do
  n=$(grep -a -c 'CHECK ok' "$f" 2>/dev/null || echo 0)
  [ "$n" = "$N_CHECKS" ] || { echo "SMOKE-FAIL $f has $n of $N_CHECKS CHECK ok lines (skip marker kept)"; exit 1; }
done
grep -a -h -o 'INFO arm [AB] image [^ ]*' "$H"/smoke/A.0.txt "$H"/smoke/B.0.txt
rm -f "$SKIPF" && echo "SMOKE-OK: skip marker removed, the timed A/B is armed"

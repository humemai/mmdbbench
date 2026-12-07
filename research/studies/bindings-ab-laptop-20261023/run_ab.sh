#!/usr/bin/env bash
# RE-PINNED 2026-11-06 [repin-pair 2f28a328be-a3a5d12457]: env.sh names the released 26.11.1 pair; only the arms.txt line below (the pair it prints) changed. Older comment lines are history.
# REMOVE WHEN: the bindings speed study (../bindings-ab-20261021/README.md, this folder's README.md) is finished and its tables are in bindings/python/docs.
# Laptop night-queue wrapper, PORTED 2026-10-30 (README amendment): the arms of tiers 1, 2, 3, 5 of plan.sh (ingest dataframe/Arrow/columns, udf, callbacks; materialize and loadpath dropped) on the matched dev pair, native FIRST then jvm, tier by tier
# (each tier finishes on both packages before the next starts). Wheels: SHA256SUMS (env.sh); Python 3.12; the package trees under ~/build-scratch/bindings-ab-laptop/x (prep.sh).
# Every pair ROUND holds the shared timed lock (night_lib.sh), night_arm_gate before every run, cores 6,7 (CPUS), NIGHT_DEADLINE rolling: exit 75 = paused (finished runs are skipped on the next start), 4 = EMPTY_MAX (3) runs in a row without a RESULT line
# (abort, nothing was timed), 1 = a pinned file or wheel changed.
# Output: $OUT (default ./ab)/<package>/<pair>/. Env: OUT, TIERS (default "1 2 3 5"), PACKAGES (default "native jvm"), ROUNDS/MAX (plan.sh: 12/20), LIMIT=n (first n pairs of each plan call; dry runs), CPUS (default 6,7), NIGHT_DRY=1 (no gates, no timing claims),
# NIGHT_LOCK (dry runs: a throwaway), BIG/MID (dry runs: smaller sizes), DRY_HEAP_MB (dry runs only).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; export NIGHT_LIB=$H/../laptop-night-queue-20261022/night_lib.sh; . "$NIGHT_LIB"
O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d "tomorrow 01:30" +%s > "$O/deadline"; fi
export NIGHT_DEADLINE=$(cat "$O/deadline")
nice -n 19 bash "$H/prep.sh" || exit 1
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
WHEELS="jvm $JVM_SHA native $NATIVE_SHA"
if [ -s "$O/wheel.txt" ] && [ "$(cat "$O/wheel.txt")" != "$WHEELS" ]; then echo "$O was started on '$(cat "$O/wheel.txt")', now '$WHEELS': stop (use another OUT)"; exit 1; fi
echo "$WHEELS" > "$O/wheel.txt"
export OUT=$O STATUS_FILE=${STATUS_FILE:-$O/status.txt} CPUS=${CPUS:-6,7}
printf 'released pair 26.11.1 (bindings 2f28a328be, engine a3a5d12457): jvm %s tree %s | native %s tree %s\ncpus %s; tiers %s; packages %s; python %s; %s; %s; deadline %s\nheap: jvm = package default (MaxRAMPercentage=50), native = %s; numpy %s JPype1 %s pandas %s polars %s pyarrow %s psutil %s\n' \
  "$JVM_SHA" "$JVM_TREE_SHA" "$NATIVE_SHA" "$NATIVE_TREE_SHA" "$CPUS" "${TIERS:-1 2 3 5}" "${PACKAGES:-native jvm}" "$PYV" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$(date -d @"$NIGHT_DEADLINE" '+%F %T')" "$NATIVE_ISOLATE_ARGS" "$NP" "$JP" "$PD" "$PL" "$PA" "$PS" > "$O/arms.txt"
for t in ${TIERS:-1 2 3 5}; do
  for p in ${PACKAGES:-native jvm}; do
    echo "$(date +%T) tier $t package $p start"
    PACKAGE=$p "$H/plan.sh" run "$t"; rc=$?
    [ "$rc" = 75 ] && { echo "$(date +%T) tier $t $p paused at the deadline"; exit 75; }
    [ "$rc" = 0 ] || { echo "$(date +%T) tier $t $p rc=$rc: stop"; exit $rc; }
  done
done
echo ALLDONE

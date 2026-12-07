#!/usr/bin/env bash
# REMOVE WHEN: the jvm-flags-ab-laptop study is finished. run_one.sh ARM [side]: ONE fresh process of mix.py on the pinned wheel with the arm's JVM flags (env.sh). Stdout = the RESULT / CHECK / INFO / CHK lines (RESULT rows end with cfg=<gc>[+coh] read inside the JVM).
# side: an UNTIMED run with `-Xlog:gc:file=$SIDE_LOG` (default $WORK0/side-logs/mix.<arm>.gclog); `GCSUM {...}` (gcsum.py: pauses, GC share of the process wall) is printed after the lines. No gate.
# Env: CPUS (default 6,7), GATE (1: night_gate first; 0 = none), RAW (dir: the full log of a timed run). Exit 3 when night_gate gave up (deadline + 30 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; SIDE=${2:-}; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}
JARGS=$(arm_args "$ARM") || { echo "unknown arm $ARM" >&2; exit 2; }; mkdir -p "$WORK0"
if [ -n "$SIDE" ]; then mkdir -p "$WORK0/side-logs"; GL=${SIDE_LOG:-$WORK0/side-logs/mix.$ARM.gclog}; rm -f "$GL"; JARGS="$JARGS -Xlog:gc:file=$GL"
else [ "$GATE" = 1 ] && { night_gate || exit 3; }; fi
log=$(mktemp "$WORK0/run-XXXXXX.log"); s=$(date +%s.%N)
ARCADEDB_JVM_ARGS="$JARGS" CPUS=$CPUS "$H/py.sh" mix.py > "$log" 2>&1; e=$(date +%s.%N)
grep -a -E "^(RESULT|CHECK ok|INFO |CHK )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError" "$log"
[ -z "$SIDE" ] && [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; cp "$log" "$RAW/mix.$ARM.log"; }
if [ -n "$SIDE" ]; then echo "GCSUM $(python3 -I "$H/gcsum.py" "$GL" "$(python3 -c "print(round($e-$s,2))")")"; fi
rm -f "$log"; exit 0

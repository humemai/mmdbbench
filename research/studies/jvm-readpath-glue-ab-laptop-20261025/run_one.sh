#!/usr/bin/env bash
# REMOVE WHEN: the jvm-readpath-glue-ab-laptop study is finished. run_one.sh ARM: ONE fresh process of bench.py on the wheel of the arm (env.sh arm_wheel). Stdout = the RESULT / CHECK / INFO lines (RESULT rows end with cfg=<main|new> read inside the JVM).
# Env: CPUS (default 6,7), GATE (1: night_gate first; 0 = none), RAW (dir: the full log of a timed run), RP_* sizes (bench.py). Exit 3 when night_gate gave up (deadline + 30 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}
W=$(arm_wheel "$ARM") || { echo "unknown arm $ARM" >&2; exit 2; }; mkdir -p "$WORK0"
[ "$GATE" = 1 ] && { night_gate || exit 3; }
log=$(mktemp "$WORK0/run-XXXXXX.log")
WHEEL=$W CPUS=$CPUS "$H/py.sh" bench.py > "$log" 2>&1
grep -a -E "^(RESULT|CHECK ok|CHECK FAIL|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError" "$log"
[ -n "${RAW:-}" ] && { mkdir -p "$RAW"; cp "$log" "$RAW/rp.$ARM.log"; }
rm -f "$log"; exit 0

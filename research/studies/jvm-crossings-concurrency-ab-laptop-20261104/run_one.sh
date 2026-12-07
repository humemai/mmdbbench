#!/usr/bin/env bash
# REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study is finished. run_one.sh ARM: ONE fresh process of bench.py on the wheel tree of the arm (env.sh arm_tree), all units of CX_UNITS in it. Stdout = the RESULT / CHECK / INFO lines (RESULT rows end with cfg=<main|new> read inside the JVM).
# Env: CPUS (default 6,7), GATE (1: night_gate first; 0 = none), RAW (dir: the full log of a timed run), CX_* sizes (env.sh, bench.py). Exit 3 when night_gate gave up (deadline + 30 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
T=$(arm_tree "$ARM") || { echo "unknown arm $ARM" >&2; exit 2; }; mkdir -p "$WORK0"
[ "$GATE" = 1 ] && { night_gate || exit 3; }
log=$(mktemp "$WORK0/run-XXXXXX.log")
TREE=$T CPUS=$CPUS "$H/py.sh" bench.py > "$log" 2>&1
grep -a -E "^(RESULT|CHECK ok|CHECK FAIL|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError" "$log"
[ -n "${RAW:-}" ] && { mkdir -p "$RAW"; cp "$log" "$RAW/cx.$ARM.log"; }
rm -f "$log"; exit 0

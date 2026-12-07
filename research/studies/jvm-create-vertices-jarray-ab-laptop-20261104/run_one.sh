#!/usr/bin/env bash
# REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study is finished. run_one.sh ARM UNIT: ONE fresh process of bench.py UNIT on the tree of the arm (env.sh arm_tree). Stdout = the RESULT / CHECK / INFO / PATH lines (RESULT rows end with cfg=<main|new> read inside the JVM process).
# Env: CPUS (default 6,7; only through run_ab.sh), GATE (1: night_gate first; 0 = none), RAW (dir: the full log of a timed run), BV_* sizes (env.sh, bench.py). Exit 3 when night_gate gave up (deadline + 30 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; UNIT=$2; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
T=$(arm_tree "$ARM") || { echo "unknown arm $ARM" >&2; exit 2; }; mkdir -p "$WORK0"
case " $UNITS_ALL " in *" $UNIT "*) ;; *) echo "unknown unit $UNIT" >&2; exit 2;; esac
[ "$GATE" = 1 ] && { night_gate || exit 3; }
log=$(mktemp "$WORK0/run-XXXXXX.log")
TREE=$T CPUS=$CPUS "$H/py.sh" bench.py "$UNIT" > "$log" 2>&1
grep -a -E "^(RESULT|CHECK ok|CHECK FAIL|INFO |PATH )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError" "$log"
[ -n "${RAW:-}" ] && { mkdir -p "$RAW"; cp "$log" "$RAW/bv.$ARM.$UNIT.log"; }
rm -f "$log"; exit 0

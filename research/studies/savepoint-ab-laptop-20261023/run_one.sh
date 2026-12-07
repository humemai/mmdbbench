#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab-laptop study (README in this folder) is finished and its figures are in the report.
# run_one.sh ARM (A = savepoints ON, B = OFF): ONE fresh probe.py process on the laptop. Env: CPUS (default 6,7), GATE (1: night_gate before the process; 0 = none, dry runs; NIGHT_DRY=1 also disables the gates),
# RAW (dir: full log), plus the probe's SCALE, PASSES. Exit 3 when night_gate gave up (deadline + 30 min). Stdout = RESULT/CHECK/INFO lines.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}
[ "$GATE" = 1 ] && { night_gate || exit 3; }
out=/dev/null; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$ARM.log"; }
taskset -c "$CPUS" nice -n 0 bash -c '. "$1/env.sh"; shift; run_arm "$@"' _ "$H" "$ARM" probe.py "$ARM" 2>&1 \
  | tee "$out" | grep -a -E "^(RESULT|CHECK |INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

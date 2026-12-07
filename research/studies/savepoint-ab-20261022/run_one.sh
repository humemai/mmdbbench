#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab study is finished. run_one.sh ARM: the same process as mini_run_one.sh without any gate (laptop dry/smoke runs, untimed). Env: CPUS (default 12,13), RAW (dir for the full log), plus the probe's SCALE, PASSES, REQUIRE_SAVEPOINT.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; ARM=$1; CPUS=${CPUS:-12,13}
out=/dev/null; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$ARM.log"; }
taskset -c "$CPUS" nice -n 0 bash -c '. "$1/env.sh"; shift; run_arm "$@"' _ "$H" "$ARM" probe.py "$ARM" 2>&1 \
  | tee "$out" | grep -a -E "^(RESULT|CHECK |INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

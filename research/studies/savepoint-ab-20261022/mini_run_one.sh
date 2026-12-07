#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab study is finished. mini_run_one.sh ARM (A = savepoints on, B = off): ONE fresh process (probe.py ARM) on $CPUS (the lane); stdout = its RESULT/CHECK/INFO lines. gate_process (lane_lib.sh) = sampler + lane free + quiet window.
set -u
. "$(dirname "$0")/mini_env.sh"; ARM=$1; CPUS=${CPUS:?CPUS (the lane) must be set}
gate_process
out=/dev/null; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$ARM.log"; }
taskset -c "$CPUS" nice -n 0 bash -c '. "$1/mini_env.sh"; shift; run_arm "$@"' _ "$H" "$ARM" probe.py "$ARM" 2>&1 \
  | tee "$out" | grep -a -E "^(RESULT|CHECK |INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

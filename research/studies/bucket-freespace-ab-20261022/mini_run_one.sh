#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study (README in this folder) is finished and its figures are in the report. mini_run_one.sh ARM (A = merge base 564fcc964f, B = PR head 733686c048): ONE fresh process (probe.py ARM) on $CPUS; stdout = its RESULT/CHECK/INFO lines. gate_process = sampler + lane free + quiet window (+ cool-down in stage mode).
set -u
. "$(dirname "$0")/mini_env.sh"; ARM=$1; CPUS=${CPUS:?CPUS (the lane) must be set}
gate_process
out=/dev/null; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$ARM.log"; }
taskset -c "$CPUS" nice -n 0 bash -c '. "$1/mini_env.sh"; shift; run_arm "$@"' _ "$H" "$ARM" probe.py "$ARM" 2>&1 \
  | tee "$out" | grep -a -E "^(RESULT|CHECK |INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

#!/usr/bin/env bash
# REMOVE WHEN: the JPype glue A/B is finished. mini_run_one.sh ARM (main | branch): ONE fresh process (probe.py, all five figures) on $CPUS (the lane); stdout = its RESULT/INFO/CHECK lines. Port of run_ab.sh's `one()`: same probe, same grep; the quiet gate and the 65 C gate
# are replaced by gate_process (lane_lib.sh: sampler + lane free + quiet window; the thermal cool-down gate is off because lanes run together). PROBE_ARGS="--rows 20000 ..." = smaller probe (dry tests only; unset on mini).
set -u
. "$(dirname "$0")/mini_env.sh"; ARM=$1; CPUS=${CPUS:?CPUS (the lane) must be set}
gate_process
read -ra PA <<< "${PROBE_ARGS:-}"
taskset -c "$CPUS" nice -n 0 bash -c '. "$1/mini_env.sh"; shift; run_arm "$@"' _ "$H" "$ARM" probe.py "$ARM" "${PA[@]}" 2>&1 | grep -a -E "^(RESULT|CHECK ok|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)"

#!/usr/bin/env bash
# REMOVE WHEN: the native-ab study is finished. mini_run_one.sh ARM (A = JPype 26.10.2 wheel, B = native image): four fresh processes (cold, oltp, sql, graph) one after the other on $CPUS (the lane); stdout = their
# RESULT/CHK/INFO/CHECK lines. Port of run_one.sh: same probe, same uv recipes, same grep; the 65 C gate is gone (lanes run together), gate_process (lane_lib.sh) = sampler + lane free + quiet window. RAW=<dir>: full logs.
set -u
. "$(dirname "$0")/mini_env.sh"; ARM=$1; CPUS=${CPUS:?CPUS (the lane) must be set}
for WL in cold oltp sql graph; do
  gate_process
  out=/dev/null; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$ARM.$WL.log"; }
  taskset -c "$CPUS" nice -n 0 bash -c '. "$1/mini_env.sh"; shift; run_arm "$@"' _ "$H" "$ARM" probe.py "$WL" 2>&1 \
    | tee "$out" | grep -a -E "^(RESULT|CHECK ok|INFO |CHK )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
done

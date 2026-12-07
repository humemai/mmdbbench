#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab study is finished. mini_run_one.sh ARM: A = no cache, B1 = broad-trained cache, B2 = tiny-trained cache (-XX:AOTMode=on for the cache arms so an unusable cache fails the run). One fresh process on $CPUS (the lane).
# Port of run_one.sh: same probe, flags and grep; gate_process (lane_lib.sh) = sampler + lane free + quiet window before the process (no cool-down gate: lanes run together).
set -u
. "$(dirname "$0")/mini_env.sh"; CPUS=${CPUS:?CPUS (the lane) must be set}
case $1 in A) ARGS="";; B1) ARGS="-XX:AOTCache=$CACHE_DIR/broad.aot -XX:AOTMode=on";; B2) ARGS="-XX:AOTCache=$CACHE_DIR/tiny.aot -XX:AOTMode=on";; esac
gate_process
ARCADEDB_JVM_ARGS="$ARGS" taskset -c $CPUS nice -n 0 "$H/mini_py.sh" probe.py 2>&1 | grep -a -E "^(RESULT|CHECK ok|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)"

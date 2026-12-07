#!/usr/bin/env bash
# Whole chain, detached: build toolchain (quiet_build, NEED_GB=16) -> probe.sh (which builds the servers and runs the arms through quiet_build).
# Launch: setsid nohup bash chain.sh > out/chain.out 2>&1 < /dev/null &      Last line of out/chain.out: "G1-CHAIN-DONE rc=..."
set -u; A=$(cd "$(dirname "$0")" && pwd); W=${G1_WORK:-$HOME/build-scratch/graal-g1/work}; mkdir -p "$A/out" "$W/logs"
NEED_GB=16 JOB_MEM_GB=17 bash "$A/../../tools/quiet_build.sh" bash "$A/build.sh" > "$W/logs/build.out" 2>&1 < /dev/null
tail -1 "$W/logs/build.out" | grep -q 'G1-BUILD-DONE rc=0' || { echo "G1-CHAIN-DONE rc=build-failed: $(tail -1 "$W/logs/build.out")"; exit 1; }
bash "$A/probe.sh" > "$A/out/probe.out" 2>&1 < /dev/null; rc=$?
echo "G1-CHAIN-DONE rc=$rc"; exit $rc

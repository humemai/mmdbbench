#!/usr/bin/env bash
# Whole chain, detached: stage 0 build.sh (NIK extract + HelloWorld smoke, quiet_build NEED_GB=4) -> probe.sh (builds the servers and runs the arms through quiet_build).
# Launch: setsid nohup bash chain.sh > out/chain.out 2>&1 < /dev/null &      Last line of out/chain.out: "NIK-CHAIN-DONE rc=..."
# REMOVE WHEN: the verdict in out/summary.txt is folded into the native GC decision (README) or the study is dropped. UNTIMED: GC counts, pause share, RSS only.
set -u; A=$(cd "$(dirname "$0")" && pwd); W=${NIK_WORK:-$HOME/build-scratch/nik/work-pgc-20261025}; mkdir -p "$A/out" "$W/logs"
NEED_GB=4 JOB_MEM_GB=5 bash "$A/../../tools/quiet_build.sh" bash "$A/build.sh" > "$W/logs/build.out" 2>&1 < /dev/null
tail -1 "$W/logs/build.out" | grep -q 'NIK-BUILD-DONE rc=0' || { echo "NIK-CHAIN-DONE rc=build-failed: $(tail -1 "$W/logs/build.out")"; exit 1; }
bash "$A/probe.sh" > "$A/out/probe.out" 2>&1 < /dev/null; rc=$?
echo "NIK-CHAIN-DONE rc=$rc"; exit $rc

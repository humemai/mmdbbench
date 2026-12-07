#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study is finished. smoke.sh: LAPTOP, UNTIMED proof that probe.py runs on both arms (prep.sh trees, one process per arm, no gates). Nothing here is a measurement.
# Run: NEED_GB=6 JOB_MEM_GB=7 ../../tools/quiet_build.sh bash smoke.sh > smoke.log 2>&1   Env: SCALE (default 20), PASSES (default 1; FULL=1 uses SCALE=1 PASSES=3 to read one process's wall time), CPUS (default 12,13).
set -u; H=$(cd "$(dirname "$0")" && pwd); SM=${SMOKE_DIR:-$HOME/build-scratch/bucket-freespace-ab-smoke}; mkdir -p "$SM"
echo "SMOKE (untimed, laptop, $(date -Is)): this log proves the chain runs; no number in it is a measurement"
"$H/prep.sh" "$H/pin" "$SM/tree" || exit 1
for arm in A B; do s=$(date +%s.%N)
  PIN=$H/pin TREE=$SM/tree BENCH_WORK=$SM/work SCALE=${SCALE:-20} PASSES=${PASSES:-1} CPUS=${CPUS:-12,13} "$H/run_one.sh" $arm > "$SM/run.$arm.txt" 2>&1; e=$(date +%s.%N)
  echo "arm $arm: wall_s $(python3 -c "print(round($e-$s,1))")"; grep -a -E '^RESULT|^CHECK|^INFO|Error|Traceback' "$SM/run.$arm.txt" | cut -c1-260; done
touch "$SM/smoke.done"

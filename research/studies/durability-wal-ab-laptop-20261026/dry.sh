#!/usr/bin/env bash
# REMOVE WHEN: the durability-wal-ab-laptop study is finished. dry.sh: the UNTIMED dry run (plumbing only; no number of it is ever reported), started through quiet_build (the laptop scheduling rule: nothing runs outside it):
#   NEED_GB=6 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1      (the JVM sees the scope's memory limit: its default heap is 50% of that; the native arms get the explicit 50% of MemTotal)
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, small shapes (500 transactions over 2,000 accounts; 100,000 documents), output in dry/. Then `python3 dry_report.py --write` fills the README.
# First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=${CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/durability-wal-dry.lock DUR_TX=${DUR_TX:-500} DUR_ACCTS=${DUR_ACCTS:-2000} DUR_DOCS_N=${DUR_DOCS_N:-100000} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"

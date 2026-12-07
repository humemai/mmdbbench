#!/usr/bin/env bash
# REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. dry.sh: the UNTIMED dry run (plumbing only, no claim, its numbers are never reported), started through quiet_build (CORES.md: nothing runs on the laptop outside it):
#   NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1      (the JVM sees the scope's memory limit: its default heap is 50% of that)
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down; also skips the wait for ~/build-scratch/.laptop-quiet, which quiet_build raises itself), a throwaway lock, SCALE=50 (D1 2,000 docs, D2 20,000, D3 2,000 V / 10,000 E, D4 2,000 x 768-d + 2,000 docs),
# its OWN small templates in $BASE/tpl-dry (built by this run through tpl.sh), rounds 0..1, REPS=3, sidecar heap sweep in round 0 only, output in dry/. First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/reopen-first-query-dry.lock SCALE=${SCALE:-50} TPL=$HOME/build-scratch/reopen-first-query-ab/tpl-dry WORK=$HOME/build-scratch/reopen-first-query-ab/work-dry
export NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} SIDE=${SIDE:-1} REPS=${REPS:-3} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"

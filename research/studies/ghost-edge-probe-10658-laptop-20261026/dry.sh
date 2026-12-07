#!/usr/bin/env bash
# REMOVE WHEN: the ghost-edge-probe-10658-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh
# Cores 14,15 (the containers are pinned there by run1.sh), NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 on small shapes (AM_N 20000, DN_N 6000, 0.5 s warm-up, 1 s timed floor), output in dry/.
# Then (FULL=1, default) ONE run of arm A at the full shapes per workload (dry/full.<wl>.txt): the per-run seconds the README's estimate is scaled from. Nothing here is a timing claim.
# First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up): quiet_build stops NEW timed runs, and this job must not overlap the run that is still going.
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/ghost-probe-10658-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry} AM_N=${AM_N:-20000} DN_N=${DN_N:-6000} WARM_S=${WARM_S:-0.5} TIME_S=${TIME_S:-1}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
bash "$H/run_ab.sh"; rc=$?
echo "$(date +%T) run_ab.sh rc $rc"
if [ "${FULL:-1}" = 1 ]; then
  for wl in am dn; do
    echo "$(date +%T) full-shape run $wl (arm A)"
    ( unset AM_N DN_N WARM_S TIME_S; export CORES=14-15 NICE=19; bash "$H/run_one.sh" A "$wl" > "${DRY_OUT:-$H/dry}/full.$wl.txt" 2>&1 )
    grep -a -E '^(CHECK|# run_seconds|INFO graph|INFO run)' "${DRY_OUT:-$H/dry}/full.$wl.txt"
  done
fi
exit $rc

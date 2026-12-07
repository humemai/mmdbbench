#!/usr/bin/env bash
# REMOVE WHEN: the vectorapi-native-ab-laptop study is finished. dry.sh: the UNTIMED dry run (plumbing only; its numbers are never reported), normally called by release.sh, started through quiet_build from this folder:
#   NEED_GB=8 JOB_MEM_GB=12 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./release.sh > release.log 2>&1
# EVERY arm loads ITS OWN image ($IMG/<ARM>, env.sh): there is no shipped-only mode (run_ab.sh refuses to start without $IMG/READY, which release.sh sets only after prep.sh pinned the four distinct images), so a broken image (the -O or -march of a master build, a Vector
# API image that cannot load jdk.incubator.vector, a provider that falls back to the scalar default) fails here and not in the timed run. vec.py CHECKs per run that the mapped libarcadedb.so is the arm's file and that jvector selected the arm's provider.
# Phase 1 (dry/): every unit at SCALE=20 (N and the query counts divided by 20; the dimensions stay), rounds 0..1 = 30 runs, cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, equal explicit 5 GiB isolate heap (EXTRA_NATIVE, dry runs only).
# Phase 2 (dry-full/, only with FULL=1, not part of the release): every unit at the FULL shape, round 0 only (15 runs, about 1.2 h by the model in the README): the per-run seconds of the full shape for the estimate.
# A previous dry/ is renamed aside first (a stale dry/ would be skipped as "finished units" and pass the gate without running). First waits until nothing is busy on the timed cores 6,7 (quiet_build stops NEW timed runs; a run in flight must not overlap).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/vectorapi-dry.lock EXTRA_NATIVE="-Xmx5g"
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
rc=0
if [ "${PHASE1:-1}" = 1 ]; then
  [ -e "$H/dry" ] && mv "$H/dry" "$H/dry.old.$(date +%Y%m%d-%H%M%S)"
  echo "$(date +%T) phase 1 starts"; NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) SCALE=${SCALE:-20} NROUNDS=1 OUT=$H/dry bash "$H/run_ab.sh"; rc=$?; echo "$(date +%T) phase 1 rc=$rc"
fi
if [ "${FULL:-0}" = 1 ] && [ "$rc" = 0 ]; then
  [ -e "$H/dry-full" ] && mv "$H/dry-full" "$H/dry-full.old.$(date +%Y%m%d-%H%M%S)"
  echo "$(date +%T) phase 2 starts"; NIGHT_DEADLINE=$(( $(date +%s) + 14400 )) SCALE=1 NROUNDS=0 OUT=${OUT2:-$H/dry-full} bash "$H/run_ab.sh"; echo "$(date +%T) phase 2 rc=$?"
fi
echo "dry.sh finished"
exit "$rc"

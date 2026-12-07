#!/usr/bin/env bash
# REMOVE WHEN: the upstream PR for #10656 is merged or withdrawn. Untimed dry run (plumbing only, no timing claim): run through quiet_build from this folder:
#   NEED_GB=8 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh
# Small shapes (ND=200000 NV=20000 DEG=5), cores 14,15, one round (k = 0 and 1 so both ABBA orders run), throwaway lock, no gates. Output in dry/ (databases in ~/build-scratch/varint-10656-ab-laptop-20261026/). Mentions night_lib.sh through run_ab.sh.
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/varint-10656-dry.lock CPUS=14,15 NROUNDS=1 MAXR=1 OUT=$H/dry ND=${ND:-200000} NV=${NV:-20000} DEG=5 NIGHT_DEADLINE=$(( $(date +%s) + 7200 ))
export REPS=${REPS:-"iter=3 sqlf=3 idx=5 walk=3 hop=3 warm=1 nl=20000 hopn=2000"}
date '+%F %T'; bash "$H/run_ab.sh"; echo "run_ab rc $?"; date '+%F %T'

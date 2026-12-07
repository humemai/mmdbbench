#!/usr/bin/env bash
# REMOVE WHEN: the jvm-readpath-glue-ab-laptop-20261103 study is finished. Untimed dry run of run_ab.sh (no gates, throwaway lock, cores 14,15, no timing claim): ONE round (NROUNDS=1 MAXR=1) of A B Z at small shapes, into dry/ (log dry.log).
# Run it through quiet_build: cd ../.. && NEED_GB=5 JOB_MEM_GB=7 HEAVY_CPUS=14,15 tools/quiet_build.sh ./repros/jvm-readpath-glue-ab-laptop-20261103/dry.sh
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/dry-readpath-20261103.lock CPUS=${CPUS:-14,15} NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${OUT:-dry}
export RP_ND=${RP_ND:-20000} RP_NLOOK=${RP_NLOOK:-10000} RP_NFIRST=${RP_NFIRST:-10000} RP_NONE=${RP_NONE:-5000} RP_NCOUNT=${RP_NCOUNT:-2000} RP_NDOC=${RP_NDOC:-3000} RP_NTX=${RP_NTX:-2000} RP_MIX_S=${RP_MIX_S:-5} RP_NV=${RP_NV:-2000} RP_NE=${RP_NE:-4000}
s=$(date +%s); ./run_ab.sh > dry.log 2>&1; rc=$?; echo "run_ab rc=$rc wall_s $(( $(date +%s) - s ))" >> dry.log; exit $rc

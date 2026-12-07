#!/usr/bin/env bash
# REMOVE WHEN: the jvm-flags-ab-laptop study is finished. Untimed dry run of run_ab.sh (no gates, throwaway lock, cores 14,15, no timing claim): ONE round (NROUNDS=1 MAXR=1) of the five arms A B C Z D (D = ZGC, plumbing only) with sidecars, into dry/.
# Run it through quiet_build: NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 tools/quiet_build.sh repros/jvm-flags-ab-laptop-20261025/dry.sh   (sizes: env.sh, or MIX_* in the environment)
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/dry-jvmflags.lock CPUS=${CPUS:-14,15} NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} SIDE_ROUNDS=${SIDE_ROUNDS:-1} OUT=${OUT:-dry-rel-26.11.1} ARMS_RUN=${ARMS_RUN:-"A B Z"}
s=$(date +%s); { CPUS=$CPUS ./py.sh ../../tools/wheel_proof.py "$(. ./env.sh; echo "$WHEEL")" 2>&1 < /dev/null | grep -a -E '^(PROOF|Traceback|[A-Za-z.]*(Error|Exception))' || echo 'PROOF-FAILED'; } > dry-rel.proof 2>&1; ./run_ab.sh > dry-rel.log 2>&1; echo "run_ab rc=$? wall_s $(( $(date +%s) - s ))" >> dry-rel.log

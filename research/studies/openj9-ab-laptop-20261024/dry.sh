#!/usr/bin/env bash
# REMOVE WHEN: the openj9-ab-laptop study is finished. dry.sh: untimed dry run of run_ab.sh end to end (no gates, throwaway lock and scratch cache, cores 14,15, 1 round = round 0, an A run and a B run, no timing claim). Run it through quiet_build:
#   NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=14,15 tools/quiet_build.sh repros/openj9-ab-laptop-20261024/dry.sh      Output in dryab/ (arms.txt, A.k.txt, B.k.txt, ab.txt, wall.txt) and dry.out.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; rm -rf dryab; export NIGHT_DRY=1 CPUS=14,15 NROUNDS=0 OUT=dryab SCC_DIR=$HOME/build-scratch/openj9-ab-dry/scc NIGHT_LOCK=$HOME/build-scratch/openj9-ab-dry/lock NIGHT_DEADLINE=$(( $(date +%s) + 36000 ))
mkdir -p "$HOME/build-scratch/openj9-ab-dry"; s=$(date +%s.%N); ./run_ab.sh > dry.out 2>&1; echo "run_ab rc=$? wall_s $(python3 -c "print(round($(date +%s.%N)-$s,1))")" > dry.wall; cat dry.wall >> dry.out

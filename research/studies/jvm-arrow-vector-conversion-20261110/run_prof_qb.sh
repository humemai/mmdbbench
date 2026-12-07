#!/usr/bin/env bash
# run_prof_qb.sh LABEL [TREE]: run_prof.sh through quiet_build on cores 14-15 (NEED_GB=4 JOB_MEM_GB=4; P1=1 only for release-urgent work, so the gate applies). REMOVE WHEN: the fix is merged.
set -u
H=$(cd "$(dirname "$0")" && pwd)
LABEL=${1:?label}; TREE=${2:-$HOME/build-scratch/wt-vecconv-tree}
HEAVY_CPUS=${HEAVY_CPUS:-14-15} NEED_GB=4 JOB_MEM_GB=4 QB_JOB=vecconv-$LABEL \
  bash "$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh" bash "$H/run_prof.sh" "$LABEL" "$TREE"

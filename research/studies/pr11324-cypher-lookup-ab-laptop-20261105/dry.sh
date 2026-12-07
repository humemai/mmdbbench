#!/usr/bin/env bash
# REMOVE WHEN: this folder is deleted. dry.sh: the dry run of the timed lines of pr11324-cypher-lookup-ab-laptop-20261105 (README "Dry run"). MEASURE 0, cores 14,15, NIGHT_DRY=1 (no gates, no timing claim), a scratch lock (the real timed lock would block it behind
# the timed lane), rounds 0..1 of the lookup set on both JDKs for the ab line (B = the merge) and for the aa line (B = A again), wrapped in quiet_build by tools/measure_queue.sh. It uses run1-nowait.sh as RW_RUN1: a copy of
# ../regression-sweep-66e6cadca0-20261021/run1.sh without its two quiet-flag lines (the dry run itself holds the flag). It ends with release.sh, which removes the two skip markers only if every check passes. Output: dry-ab.out, dry-aa.out, release.out.
set -u; H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1; mkdir -p "$HOME/build-scratch/tmp" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/tmp/pr11324-dry.lock CORES=14-15 NROUNDS=1 MAXR=1 RW_RUN1=$H/run1-nowait.sh
bash identity.sh check ab > dry-identity.out 2>&1 || { echo "dry run FAILED: identity (dry-identity.out)"; exit 1; }
PT=ab OUT=dry-ab bash run_ab.sh > dry-ab.out 2>&1 || { echo "dry run FAILED: dry-ab.out"; exit 1; }
PT=aa OUT=dry-aa bash run_ab.sh > dry-aa.out 2>&1 || { echo "dry run FAILED: dry-aa.out"; exit 1; }
bash release.sh > release.out 2>&1; rc=$?; cat release.out; exit $rc

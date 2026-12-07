#!/bin/bash
# build the merged branch (master 0cab3f21 + sigint-v2) and run the signal suites on both JDKs. REMOVE WHEN: PR 1499 merged.
cd $BUILD_SCRATCH/jpype-signals
$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/jpype-signals/build2.sh m1499 $BUILD_SCRATCH/jpype-signals/wt-1499 > results/build-m1499.log 2>&1 || { echo BUILD-FAIL >> results/build-m1499.log; exit 1; }
$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/jpype-signals/run_suites.sh m1499 $BUILD_SCRATCH/jpype-signals/wt-1499 21
$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/jpype-signals/run_suites.sh m1499 $BUILD_SCRATCH/jpype-signals/wt-1499 25
echo MERGE1499-DONE > results/m1499.done

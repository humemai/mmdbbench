#!/usr/bin/env bash
# run_after.sh: after the fix, through quiet_build on cores 14-15 and one job at a time: the tests, the edge-case probe, the untimed profile. REMOVE WHEN: the fix is merged.
set -u
H=$(cd "$(dirname "$0")" && pwd); QB=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh; TREE=$HOME/build-scratch/wt-vecconv-tree
export HEAVY_CPUS=14-15 NEED_GB=4 JOB_MEM_GB=4
QB_JOB=vecconv-tests-after bash "$QB" bash "$H/run_tests.sh" "$TREE" > "$H/out/tests.after.log" 2>&1; echo "tests rc=$?"
"$H/run_probe_qb.sh" after; echo "probe done"
"$H/run_prof_qb.sh" after "$TREE" > "$H/out/after.log" 2>&1; echo "profile rc=$?"

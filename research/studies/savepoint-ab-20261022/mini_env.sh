# REMOVE WHEN: the savepoint-ab study (README in this folder) is finished and its figures are in the report. Sourced by mini_driver.sh and mini_run_one.sh ON MINI (folder ~/ab-2610/repros/savepoint-ab-20261022).
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STUDY=savepoint-ab-20261022; TAG=savepoint-ab; LANE=${LANE:-2}; RUN_ONE=$H/mini_run_one.sh   # lane 2 = P cores 6,8 (SMT siblings 7,9 idle); LANE=3 (E cores 12,13) only if the queue says so
. "$H/lane_lib.sh"
TREE=${TREE:-$AB/scratch/savepoint-ab-tree-20261022}; BENCH_WORK=${BENCH_WORK:-$AB/scratch/savepoint-ab-work}
. "$H/env.sh"

# REMOVE WHEN: the bucket-freespace-ab study (README in this folder) is finished and its figures are in the report. Sourced by mini_driver.sh and mini_run_one.sh ON MINI (folder ~/ab-2610/repros/bucket-freespace-ab-20261022).
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STUDY=bucket-freespace-ab-20261022; TAG=bucket-freespace; LANE=${LANE:-1}; RUN_ONE=$H/mini_run_one.sh   # run as a lane job (LANE=2|3) only if a calibration passes; the registered way is the single-lane fallback stage (LANE_MODE=stage, lane 1, CPUs 2,4)
. "$H/lane_lib.sh"
TREE=${TREE:-$AB/scratch/bucket-freespace-ab-tree-20261022}; BENCH_WORK=${BENCH_WORK:-$AB/scratch/bucket-freespace-ab-work}
. "$H/env.sh"
[ "${LANE_MODE:-}" = stage ] && . "$HOME/ab-2610/lanes/stage_mode.sh"   # fallback_stage.sh sets it: lane 1, wait_alone, cool-down gate before every timed process

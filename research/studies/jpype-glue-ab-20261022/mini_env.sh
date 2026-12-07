# REMOVE WHEN: the JPype glue A/B (README.md in this folder) is finished and its figures are in the guide. Sourced by mini_driver.sh and mini_run_one.sh ON MINI (folder ~/ab-2610/repros/jpype-glue-ab-20261022).
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STUDY=jpype-glue-ab-20261022; TAG=jpype-glue; LANE=2; RUN_ONE=$H/mini_run_one.sh      # lane 2 = P cores 6,8 (SMT siblings 7,9 idle), queued after native-ab
MAXR=${MAXR:-20}                                      # the README's cap (lane_lib.sh would default to 24); set BEFORE lane_lib.sh
. "$H/lane_lib.sh"
WHEEL_MAIN=$(ls "$H"/wheels/main/*.whl 2>/dev/null | head -1); WHEEL_BRANCH=$(ls "$H"/wheels/branch/*.whl 2>/dev/null | head -1)   # make_arms.py output, cp312, ONE base wheel, +main / +branch
PYV=3.12; NP=2.5.0; JP=1.7.1                          # as the native-ab mini port (JPype1 pinned so both arms and every study on mini use one JPype: the study is about JPype crossings)
export BENCH_WORK=$AB/scratch/jpype-glue-work
run_arm() { # run_arm ARM python-args...  (ARM = main | branch): py.sh of the laptop study with the same uv recipe plus the two pins. UV_OFFLINE=1 is exported by the driver after its warm-up.
  local arm=$1 w; shift; cd "$H" || return 1
  case $arm in main) w=$WHEEL_MAIN;; branch) w=$WHEEL_BRANCH;; *) return 2;; esac
  uv run --no-project --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$w" python "$@"
}
[ "${LANE_MODE:-}" = stage ] && . "$AB/lanes/stage_mode.sh"   # fallback: single-lane, cool-down-gated stage on lane 1 after qMA06 (~/ab-2610/lanes/README.md)

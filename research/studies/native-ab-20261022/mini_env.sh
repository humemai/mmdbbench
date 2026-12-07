# REMOVE WHEN: the native-ab study (README in this folder) is finished and its figures are in the report. Sourced by mini_driver.sh and mini_run_one.sh ON MINI (folder ~/ab-2610/repros/native-ab-20261022).
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STUDY=native-ab-20261022; TAG=native-ab; LANE=2; RUN_ONE=$H/mini_run_one.sh      # lane 2 = P cores 6,8 (SMT siblings 7,9 idle), the calibration's lane layout
. "$H/lane_lib.sh"
PIN=$H/pin                                            # copy of ~/build-scratch/native-ab/20261022 on the laptop: lib/ (libarcadedb.so + libjvector), glue/ (native-spike de5844aea0), PIN.txt, SHA256SUMS
WHEEL_JPYPE=$H/wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl   # PyPI 26.10.2, same engine jar as inside libarcadedb.so
PYV=3.12; ISOLATE_ARGS="-Xmx4g"; NP=2.5.0; JP=1.7.1   # as env.sh of the laptop study
export BENCH_WORK=$AB/scratch/native-ab-work
run_arm() { # run_arm ARM python-args...: the laptop's two uv recipes. UV_OFFLINE=1 is exported by the driver after its warm-up (mini has the network for the warm-up only).
  local arm=$1; shift; cd "$H" || return 1
  if [ "$arm" = A ]; then
    env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH \
      uv run --no-project --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$WHEEL_JPYPE" python "$@"
  else
    env ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$PIN/lib/libarcadedb.so" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$PIN/glue" \
      uv run --no-project --python $PYV --with "numpy==$NP" --with "JPype1==$JP" python "$@"
  fi
}

#!/usr/bin/env bash
# run_exp311.sh PYVER: the py311 crash experiments, one job (start it through quiet_build, P1=1, cores 12-15). REMOVE WHEN: the crash is closed.
# E1 the single heap test, E2 the whole new test file, E3 the same load without tracemalloc, E4 with tracemalloc on the new route,
# E5 with tracemalloc on the old route in the new tree (to_pylist), E6/E7 the released 26.11.1 tree (arm A, GraphBatch) with and without tracemalloc.
# Every line prints its exit code (139 = SIGSEGV). Logs: out311/PYVER.<name>.log
set -u
PYV=${1:?python}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out311; mkdir -p "$O" "$HOME/build-scratch/wt-vecconv-work"
WT=${WT:-$HOME/build-scratch/wt-vecconv2}; TREE=${TREE:-$HOME/build-scratch/wt-vecconv2-tree}; ATREE=$HOME/build-scratch/result-transport-ab-pair-release-26.11.1/x/jvm
DEPS=(--with numpy --with pyarrow --with pandas --with JPype1==1.7.1 --with polars --with requests --with pytest)
FILE=tests/test_arrow_vector_column_jvm.py; HEAPT=test_the_python_heap_of_one_batch_stays_below_twice_the_flat_buffer
ts() { # NAME CMD...
  local name=$1; shift
  "$@" > "$O/$PYV.$name.log" 2>&1 < /dev/null; local rc=$?
  echo "$PYV $name rc=$rc  $(grep -h -m1 -E 'EXP ok|passed|failed|Fatal Python error|Segmentation' "$O/$PYV.$name.log" | cut -c1-200)"
}
pt() { ( cd "$WT" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$TREE" \
  uv run --no-project --python "$PYV" "${DEPS[@]}" python -X faulthandler -m pytest -p no:cacheprovider -q --tb=short "$@" ); }
ex() { # TREE MODE (env passes through)
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python "$PYV" "${DEPS[@]}" python -I -X faulthandler "$H/exp_tm.py" "$1" "$2"; }
ts E1_single_test pt "$FILE::$HEAPT"
ts E2_whole_file pt "$FILE"
ts E3_new_route_plain ex "$TREE" plain
ts E4_new_route_tracemalloc ex "$TREE" tm
ex_old() { EXP_OLD_ROUTE=1 ex "$@"; }
ts E5_old_route_tracemalloc ex_old "$TREE" tm
ts E6_released_A_plain ex "$ATREE" plain
ts E7_released_A_tracemalloc ex "$ATREE" tm

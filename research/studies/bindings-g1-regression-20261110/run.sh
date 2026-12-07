#!/usr/bin/env bash
# REMOVE WHEN: the g1 regression of the JVM wheel (README.md in this folder) is fixed and the fix is released.
# run.sh MODE REPS TREE...: one fresh process of g1_regression.py per (rep, tree), rep-major with the tree order rotated by the rep, so no arm owns a slot.
# TREE is NAME=DIR. The caller wraps this script in tools/quiet_build.sh with NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=12-15 (cores 12-15 only; the wrapper pins and nices it), so this script never pins by itself.
# Output: $OUT/<mode>-<name>-r<rep>.txt (stdout of the cell) and $OUT/<mode>-<name>-r<rep>.err; summarize.py reads them.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
MODE=${1:?mode profile|micro|mem}; REPS=${2:?reps}; shift 2
OUT=${G1_OUT:-$HERE/results}; WORK=${G1_WORK:-$HOME/build-scratch/bindings-g1-regression-20261110/work}
PYV=3.12; NP=${G1_NP:-2.5.4}; JP=1.7.1
EXTRA=(${G1_EXTRA:-})
JVMARGS=${G1_JVM_ARGS:-}   # optional: extra JVM flags for the cell (the glue study ran with 2 cpus and 30 GB: -Xms480m -XX:ActiveProcessorCount=2 gives this laptop cell the same initial heap and cpu count)
mkdir -p "$OUT" "$WORK"
names=(); dirs=()
for t in "$@"; do names+=("${t%%=*}"); dirs+=("${t#*=}"); done
n=${#names[@]}
for rep in $(seq 1 "$REPS"); do
  for ((i = 0; i < n; i++)); do
    k=$(( (i + rep - 1) % n )); name=${names[$k]}; tree=${dirs[$k]}
    label="$MODE-$name-r$rep"; w=$WORK/$label; rm -rf "$w"; mkdir -p "$w"
    rc=0
    ( cd "$w" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ${JVMARGS:+ARCADEDB_JVM_ARGS="$JVMARGS"} ${G1_BULK_CHUNK:+G1_BULK_CHUNK="$G1_BULK_CHUNK"} \
        timeout -k 20 1200 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" \
        python -I "$HERE/g1_regression.py" --tree "$tree" --mode "$MODE" --db "$w/db" ${EXTRA[@]+"${EXTRA[@]}"} < /dev/null \
        > "$OUT/$label.txt" 2> "$OUT/$label.err" ) || rc=$?
    echo "rc=$rc" >> "$OUT/$label.txt"
    rm -rf "$w"
    [ "$rc" = 0 ] || echo "run.sh: $label exited $rc" >&2
  done
done
echo "run.sh: done $(date -Is) mode=$MODE reps=$REPS trees=$*"

#!/usr/bin/env bash
# run_single311.sh PYV N: the new test alone, N fresh processes on PYV (the way the single heap test crashed), exit codes only. One job through quiet_build, P1=1, cores 12-15. REMOVE WHEN: the crash is closed.
set -u
PYV=${1:?python}; N=${2:?runs}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out311; WT=$HOME/build-scratch/wt-vecconv2; TREE=$HOME/build-scratch/wt-vecconv2-tree
FILE=tests/test_arrow_vector_column_jvm.py; NEW=test_the_vector_column_reaches_the_bridge_as_one_float32_view
DEPS=(--with numpy --with pyarrow --with pandas --with JPype1==1.7.1 --with polars --with requests --with pytest)
ok=0; bad=0; : > "$O/final.single.$PYV.txt"
for i in $(seq 1 "$N"); do
  ( cd "$WT" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$TREE" \
    uv run --no-project --python "$PYV" "${DEPS[@]}" python -X faulthandler -m pytest -p no:cacheprovider -q --tb=short "$FILE::$NEW" ) > "$O/last.single.log" 2>&1 < /dev/null
  rc=$?; echo "run $i rc=$rc $(grep -E 'passed|failed|Fatal' "$O/last.single.log" | tail -1 | cut -c1-80)" >> "$O/final.single.$PYV.txt"
  if [ $rc = 0 ]; then ok=$((ok + 1)); else bad=$((bad + 1)); cp "$O/last.single.log" "$O/fail.single.$PYV.$i.log"; fi
done
echo "the new test alone, python $PYV, $N fresh processes: $ok passed, $bad failed"

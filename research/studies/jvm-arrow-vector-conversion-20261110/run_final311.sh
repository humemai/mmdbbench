#!/usr/bin/env bash
# run_final311.sh: after the test fix: the new test on the OLD dataframe.py (must fail), the whole file on 3.11 / 3.12 / 3.14, the new test alone 12 times on 3.11
# (one fresh process each, the way the single heap test crashed). One job through quiet_build, P1=1, cores 12-15. REMOVE WHEN: the crash is closed.
set -u
H=$(cd "$(dirname "$0")" && pwd); O=$H/out311; WT=$HOME/build-scratch/wt-vecconv2; TREE=$HOME/build-scratch/wt-vecconv2-tree; OLD=$HOME/build-scratch/wt-vecconv2-tree-old
FILE=tests/test_arrow_vector_column_jvm.py; NEW=test_the_vector_column_reaches_the_bridge_as_one_float32_view
DEPS=(--with numpy --with pyarrow --with pandas --with JPype1==1.7.1 --with polars --with requests --with pytest)
if [ ! -e "$OLD/arcadedb/_version.py" ]; then rm -rf "$OLD" && cp -r "$TREE" "$OLD" && git -C "$WT" show dbe1670:src/arcadedb/dataframe.py > "$OLD/arcadedb/dataframe.py"; fi
pt() { # PYV TREE ARGS...
  local pyv=$1 tree=$2; shift 2
  ( cd "$WT" && env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$tree" \
    uv run --no-project --python "$pyv" "${DEPS[@]}" python -X faulthandler -m pytest -p no:cacheprovider -q --tb=short "$@" ) < /dev/null
}
echo "== new test on the OLD dataframe.py (3.12), must fail"; pt 3.12 "$OLD" "$FILE::$NEW" 2>&1 | grep -E "^E  |passed|failed" | head -6 | cut -c1-200
for v in 3.11 3.12 3.14; do echo "== whole file, python $v"; pt $v "$TREE" "$FILE" 2>&1 | grep -E "passed|failed|error|Fatal" | tail -2 | cut -c1-200; done
ok=0; bad=0; : > "$O/final.single311.txt"
for i in $(seq 1 12); do
  pt 3.11 "$TREE" "$FILE::$NEW" > "$O/last.final.log" 2>&1; rc=$?; echo "run $i rc=$rc" >> "$O/final.single311.txt"
  if [ $rc = 0 ]; then ok=$((ok + 1)); else bad=$((bad + 1)); cp "$O/last.final.log" "$O/fail.final.$i.log"; fi
done
echo "== the new test alone, python 3.11, 12 fresh processes: $ok passed, $bad failed"

#!/usr/bin/env bash
# run_exp311d.sh PYV N: where does the py311 crash sit? Fresh processes, faulthandler on, exit codes only. REMOVE WHEN: the crash is closed.
# V1 insert_arrow new route, tracemalloc started and stopped around each call (the heap test); V6 the same, tracemalloc started and never stopped;
# J1 JPype float[] + Matrix alone with start/stop; J2 the same without ever stopping; J3 the same with no tracemalloc.
set -u
PYV=${1:?python}; N=${2:?runs}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out311; S=$O/stats.d.$PYV.txt; : > "$S"
TREE=$HOME/build-scratch/wt-vecconv2-tree
DEPS=(--with numpy --with pyarrow --with pandas --with JPype1==1.7.1)
one() { # VARIANT SCRIPT ARGS...; EXP_NOSTOP in the environment of the caller
  local v=$1 script=$2; shift 2
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python "$PYV" "${DEPS[@]}" python -I -X faulthandler "$H/$script" "$@" > "$O/last.d.$v.log" 2>&1 < /dev/null
  local rc=$?; echo "$v rc=$rc" >> "$S"
  [ "$rc" != 0 ] && cp "$O/last.d.$v.log" "$O/fail.d.$PYV.$v.$(date +%s).log"
}
for i in $(seq 1 "$N"); do
  EXP_NOSTOP=0 one V1_insert_tm_stop exp_tm.py "$TREE" tm
  EXP_NOSTOP=1 one V6_insert_tm_nostop exp_tm.py "$TREE" tm
  one J1_jpype_tm_stop exp_jp2.py "$TREE" tm
  one J2_jpype_tm_nostop exp_jp2.py "$TREE" tmnostop
  one J3_jpype_plain exp_jp2.py "$TREE" plain
done
for v in V1_insert_tm_stop V6_insert_tm_nostop J1_jpype_tm_stop J2_jpype_tm_nostop J3_jpype_plain; do
  echo "$PYV $v: $(grep -c "^$v rc=0" "$S") ok, $(grep "^$v " "$S" | grep -vc 'rc=0') failed, rc list $(grep "^$v " "$S" | sed 's/.*rc=//' | sort | uniq -c | tr '\n' ' ')"
done | tee "$O/summary.d.$PYV.txt"

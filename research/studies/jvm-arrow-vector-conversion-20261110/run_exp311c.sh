#!/usr/bin/env bash
# run_exp311c.sh PYV N: N fresh processes per variant on Python PYV, faulthandler on as pytest runs it; exit codes only (139 = SIGSEGV). REMOVE WHEN: the crash is closed.
# V1 new route + tracemalloc, V2 new route plain, V3 old route (to_pylist) + tracemalloc, V4 released 26.11.1 tree (arm A, GraphBatch) + tracemalloc, V5 released tree plain.
set -u
PYV=${1:?python}; N=${2:?runs}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out311; mkdir -p "$O"; S=$O/stats.$PYV.txt; : > "$S"
TREE=${TREE:-$HOME/build-scratch/wt-vecconv2-tree}; ATREE=$HOME/build-scratch/result-transport-ab-pair-release-26.11.1/x/jvm
DEPS=(--with numpy --with pyarrow --with pandas --with JPype1==1.7.1)
one() { # VARIANT TREE MODE OLD
  local v=$1 tree=$2 mode=$3 old=$4
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 EXP_OLD_ROUTE=$old uv run --no-project --python "$PYV" "${DEPS[@]}" python -I -X faulthandler "$H/exp_tm.py" "$tree" "$mode" > "$O/last.$v.log" 2>&1 < /dev/null
  local rc=$?
  echo "$v rc=$rc" >> "$S"
  [ "$rc" != 0 ] && cp "$O/last.$v.log" "$O/fail.$PYV.$v.$(date +%s).log"
}
for i in $(seq 1 "$N"); do
  one V1_new_tm "$TREE" tm 0
  one V2_new_plain "$TREE" plain 0
  one V3_old_tm "$TREE" tm 1
  one V4_A_tm "$ATREE" tm 0
  one V5_A_plain "$ATREE" plain 0
done
for v in V1_new_tm V2_new_plain V3_old_tm V4_A_tm V5_A_plain; do
  echo "$PYV $v: $(grep -c "^$v rc=0" "$S") ok, $(grep "^$v " "$S" | grep -vc 'rc=0') failed, rc list $(grep "^$v " "$S" | sed 's/.*rc=//' | sort | uniq -c | tr '\n' ' ')"
done | tee "$O/summary.$PYV.txt"

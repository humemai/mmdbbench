#!/usr/bin/env bash
# run_exp311b.sh: discriminators for the py311 crash (one job through quiet_build, P1=1, cores 12-15). REMOVE WHEN: the crash is closed.
# E4 on 3.11 with and without faulthandler, E4 on 3.12 and 3.14, the released A tree plain and under tracemalloc (rc shown), JPype+numpy+tracemalloc alone.
set -u
H=$(cd "$(dirname "$0")" && pwd); O=$H/out311; mkdir -p "$O"
TREE=$HOME/build-scratch/wt-vecconv2-tree; ATREE=$HOME/build-scratch/result-transport-ab-pair-release-26.11.1/x/jvm
DEPS=(--with numpy --with pyarrow --with pandas --with JPype1==1.7.1)
run() { # NAME PYV FH SCRIPT ARGS...
  local name=$1 pyv=$2 fh=$3 script=$4; shift 4
  local fhx=(); [ "$fh" = 1 ] && fhx=(-X faulthandler)
  env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND PYTHONDONTWRITEBYTECODE=1 uv run --no-project --python "$pyv" "${DEPS[@]}" python -I "${fhx[@]}" "$H/$script" "$@" > "$O/$name.log" 2>&1 < /dev/null
  local rc=$?
  echo "$name py=$pyv faulthandler=$fh rc=$rc  $(grep -h -m1 -E 'EXP(JP)? ok|Fatal Python error' "$O/$name.log" | cut -c1-160)  hs_err_lines=$(grep -c 'fatal error has been detected' "$O/$name.log")"
}
run E4_311_fh 3.11 1 exp_tm.py "$TREE" tm
run E4_311_nofh 3.11 0 exp_tm.py "$TREE" tm
run E4_312_fh 3.12 1 exp_tm.py "$TREE" tm
run E4_314_fh 3.14 1 exp_tm.py "$TREE" tm
run E6_A_311_plain 3.11 1 exp_tm.py "$ATREE" plain
run E7_A_311_tm 3.11 1 exp_tm.py "$ATREE" tm
run J1_311_tm_arrow 3.11 1 exp_jp.py "$TREE" tm arrow
run J2_311_tm_np 3.11 1 exp_jp.py "$TREE" tm np
run J3_311_plain_arrow 3.11 1 exp_jp.py "$TREE" plain arrow
run J4_311_tm_arrow_nofh 3.11 0 exp_jp.py "$TREE" tm arrow
echo done

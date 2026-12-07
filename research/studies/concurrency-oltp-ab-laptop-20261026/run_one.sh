#!/usr/bin/env bash
# REMOVE WHEN: the concurrency-oltp-ab-laptop study is finished. run_one.sh ARM WL: ONE fresh process of conc_ab.py (ARM A|Z = native wheel, B = JVM wheel; WL oltp1|mixed_r1|mixed_r2|mixed_r4|writers_w1|writers_w2|writers_w4)
# on the pinned wheel tree (env.sh), pinned to $CPUS (default 6,7), nice 0. stdout = RESULT/CHECK/INFO lines only. No heap flag on the JVM arm (the bindings' default); the native arm gets the explicit equal of its default (env.sh).
# Env: CPUS, CO_NV, CO_NE, CO_OLTP_N, CO_WARM, CO_WINDOW, CO_WWINDOW (dry runs shrink them), EXTRA_JVM (dry runs only: extra JVM flags such as a heap cap under quiet_build; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; WL=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_JVM:-}" ] && { echo "run_one.sh: EXTRA_JVM is for dry runs only (the timed cores run the bindings' default heap): refusing" >&2; exit 4; }
mkdir -p "$WORK/$WL.$ARM"
COMMON=(BENCH_WORK="$WORK/$WL.$ARM" CO_NV="${CO_NV:-200000}" CO_NE="${CO_NE:-400000}" CO_OLTP_N="${CO_OLTP_N:-20000}" CO_WARM="${CO_WARM:-5}" CO_WINDOW="${CO_WINDOW:-30}" CO_WWINDOW="${CO_WWINDOW:-20}")
case $ARM in
  A|Z) env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONPATH="$TREE_NATIVE" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" "${COMMON[@]}" \
    taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null ;;
  B) JE=(); [ -n "${EXTRA_JVM:-}" ] && JE=(ARCADEDB_JVM_ARGS="$EXTRA_JVM")
    env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE_JVM" "${COMMON[@]}" \
    taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null ;;
  *) echo "run_one.sh: ARM must be A, B or Z" >&2; exit 2;;
esac | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

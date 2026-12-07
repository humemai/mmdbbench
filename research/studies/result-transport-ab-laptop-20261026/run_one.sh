#!/usr/bin/env bash
# REMOVE WHEN: the result-transport-ab-laptop study is finished. run_one.sh ARM WL: ONE fresh process of rt_ab.py (ARM A|Z = native wheel, B = JVM wheel; WL narrow|wide|vec128|vec768) on a fresh copy of the template database, pinned to $CPUS (default 6,7).
# The copy (cp -r of $TMPL/WL/db into $WORK/WL.ARM/db, then sync) happens BEFORE the process starts and is not timed; the copy is removed afterwards. Timed run: stdout = RESULT/CHECK/INFO lines, no heap flag for the JVM arm (the bindings' default), the native arm gets the explicit equal
# flag of env.sh. Env: CPUS, RT_COUNTS / RT_ROWS / RT_TMPL (dry runs), RT_PATHS (reruns of a few paths), EXTRA_JVM (dry runs only: extra JVM flags such as a heap cap under quiet_build; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; WL=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_JVM:-}" ] && { echo "run_one.sh: EXTRA_JVM is for dry runs only (the timed cores run the bindings' default heap): refusing" >&2; exit 4; }
W=$WORK/$WL.$ARM; rm -rf "$W"; mkdir -p "$W"; cp -r "$TMPL/$WL/db" "$W/db" || exit 1; sync
case $ARM in
  A|Z) TREE=$TREE_N; EXP=native; DEPS=(); NATIVE_ARGS=$ISOLATE_ARGS; JE=();;
  B)   TREE=$TREE_J; EXP=jvm;    DEPS=(--with "JPype1==$JP"); NATIVE_ARGS=; JE=(); [ -n "${EXTRA_JVM:-}" ] && JE=(ARCADEDB_JVM_ARGS="$EXTRA_JVM");;
  *) echo "run_one.sh: ARM must be A, B or Z"; exit 2;;
esac
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" ARCADEDB_NATIVE_ISOLATE_ARGS="$NATIVE_ARGS" PYTHONPATH="$TREE" RT_DB="$W/db" RT_EXPECT="$EXP" RT_ROWS="$RT_ROWS" RT_COUNTS="${RT_COUNTS:-1000,100000,1000000}" RT_PATHS="${RT_PATHS:-}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "pyarrow==$PA" --with "pandas==$PD" --with "polars==$PL" ${DEPS[@]+"${DEPS[@]}"} python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
rm -rf "$W"

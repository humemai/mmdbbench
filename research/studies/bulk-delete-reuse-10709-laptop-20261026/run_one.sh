#!/usr/bin/env bash
# REMOVE WHEN: the bulk-delete-reuse-10709-laptop study is finished. run_one.sh ARM WL: ONE fresh process of churn_ab.py (ARM A|B|C|Z, WL native|jvm = which pinned wheel tree is on PYTHONPATH, env.sh), pinned to $CPUS (default 6,7).
# Timed run: stdout = RESULT/CHECK/INFO lines, no GC logging, no gate (run_ab.sh gates before). Heap: jvm = the bindings' default (no flag); native = the wheel's default as the explicit -Xmx of env.sh.
# Env: CPUS, DOCS_N / CYCLES (dry runs: smaller shapes), EXTRA_JVM (dry runs only: extra JVM flags, jvm wheel), NATIVE_XMX_MB (dry runs only, native wheel; env.sh) - both refused on the timed cores 6,7.
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); ARM=$1; WL=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_JVM:-}" ] && { echo "run_one.sh: EXTRA_JVM is for dry runs only (the timed cores run the bindings' default heap): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${NATIVE_XMX_MB:-}" ] && { echo "run_one.sh: NATIVE_XMX_MB is for dry runs only: refusing" >&2; exit 4; }
. "$H/env.sh" || exit 1
mkdir -p "$WORK/$WL.$ARM"
case $WL in
  jvm) JE=(); [ -n "${EXTRA_JVM:-}" ] && JE=(ARCADEDB_JVM_ARGS="$EXTRA_JVM"); TREE=$TREE_JVM; WITH=(--with "numpy==$NP" --with "JPype1==$JP")
       env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$WL.$ARM" DOCS_N="${DOCS_N:-1000000}" CYCLES="${CYCLES:-5}" \
         taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null ;;
  native) TREE=$TREE_NATIVE; WITH=(--with "numpy==$NP")
       env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx${NATIVE_XMX_MB}m" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$WL.$ARM" DOCS_N="${DOCS_N:-1000000}" CYCLES="${CYCLES:-5}" \
         taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null ;;
  *) echo "run_one.sh: WL must be native or jvm" >&2; exit 2;;
esac | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

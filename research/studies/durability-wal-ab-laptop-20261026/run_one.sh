#!/usr/bin/env bash
# REMOVE WHEN: the durability-wal-ab-laptop study is finished. run_one.sh ARM UNIT: ONE fresh process of durability_ab.py (UNIT oltp-native|oltp-jvm|bulk-native|bulk-jvm; ARM A|B|C|D|E|F|Z, env.sh: the arm table) on the pinned wheel tree (env.sh),
# pinned to $CPUS (default 6,7), nice 0. stdout = RESULT/CHECK/INFO lines only. The arm's process-level setting is the only difference between arms: B = -Darcadedb.txWAL=false, D/F = -Darcadedb.maxPageRAM=<MB> (JVM wheel: ARCADEDB_JVM_ARGS;
# native wheel: appended to ARCADEDB_NATIVE_ISOLATE_ARGS); C/E are db.set_wal_flush() calls inside durability_ab.py. No heap flag on the JVM wheel (the bindings' default); the native wheel gets the explicit equal of its default (env.sh).
# Env: CPUS, DUR_TX, DUR_ACCTS, DUR_DOCS_N (dry runs shrink them), EXTRA_JVM (dry runs only: extra JVM flags such as a heap cap under quiet_build; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; UNIT=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_JVM:-}" ] && { echo "run_one.sh: EXTRA_JVM is for dry runs only (the timed cores run the bindings' default heap): refusing" >&2; exit 4; }
case $UNIT in oltp-native|oltp-jvm|bulk-native|bulk-jvm) ;; *) echo "run_one.sh: UNIT must be oltp-native, oltp-jvm, bulk-native or bulk-jvm" >&2; exit 2;; esac
WH=${UNIT##*-}; WL=${UNIT%%-*}
case $ARM in
  A|Z|C|E) PF="";;
  B) PF="-Darcadedb.txWAL=false";;
  D|F) [ "$WL" = bulk ] || { echo "run_one.sh: arm $ARM exists for the bulk units only" >&2; exit 2; }
       if [ "$ARM" = D ]; then PF="-Darcadedb.maxPageRAM=$PAGE_BIG_MB"; else PF="-Darcadedb.maxPageRAM=$PAGE_SMALL_MB"; fi;;
  *) echo "run_one.sh: ARM must be A, B, C, D, E, F or Z" >&2; exit 2;;
esac
mkdir -p "$WORK/$UNIT.$ARM"
COMMON=(BENCH_WORK="$WORK/$UNIT.$ARM" DUR_TX="${DUR_TX:-5000}" DUR_ACCTS="${DUR_ACCTS:-10000}" DUR_DOCS_N="${DUR_DOCS_N:-1000000}" DUR_PAGE_BIG_MB="$PAGE_BIG_MB" DUR_PAGE_SMALL_MB="$PAGE_SMALL_MB")
case $WH in
  native) env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONPATH="$TREE_NATIVE" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS${PF:+ $PF}" "${COMMON[@]}" \
    taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PROG" "$UNIT" "$ARM" 2>&1 < /dev/null ;;
  jvm) JA="$PF${EXTRA_JVM:+ $EXTRA_JVM}"; JE=(); [ -n "${JA# }" ] && JE=(ARCADEDB_JVM_ARGS="$JA")
    env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE_JVM" "${COMMON[@]}" \
    taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$PROG" "$UNIT" "$ARM" 2>&1 < /dev/null ;;
esac | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

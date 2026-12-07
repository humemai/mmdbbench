#!/usr/bin/env bash
# REMOVE WHEN: the cypher-vs-sql-ab-laptop study is finished. run_one.sh WHEEL ARM: ONE fresh process of cvs_ab.py on the pinned wheel tree of WHEEL (jvm|native; env.sh), pinned to $CPUS (default 6,7), nice 0. ARM A|Z = the SQL forms, B = the openCypher forms.
# stdout = RESULT/CHECK/INFO/FINDING/PLAN lines only. No heap flag on the JVM wheel (the bindings' default); the native wheel gets the explicit equal of its default (env.sh). A hard timeout ($CV_TIMEOUT, default 2700 s) ends a runaway process (it has no CHECK ok then).
# Env: CPUS, CV_NV, CV_ND, CV_SCALE, CV_SEED, CV_BATCH_ROWS (dry runs shrink them), DRY_HEAP_MB (dry runs only: an explicit heap cap for both wheels under quiet_build; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; WH=$1; ARM=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${DRY_HEAP_MB:-}" ] && { echo "run_one.sh: DRY_HEAP_MB is for dry runs only (the timed cores run the default heaps): refusing" >&2; exit 4; }
ISO=$ISOLATE_ARGS; JE=(); [ -n "${DRY_HEAP_MB:-}" ] && { ISO="-Xmx${DRY_HEAP_MB}m"; JE=(ARCADEDB_JVM_ARGS="-Xmx${DRY_HEAP_MB}m"); }
mkdir -p "$WORK/$WH.$ARM"
COMMON=(BENCH_WORK="$WORK/$WH.$ARM" CV_NV="${CV_NV:-100000}" CV_ND="${CV_ND:-1000000}" CV_SCALE="${CV_SCALE:-1}" CV_SEED="${CV_SEED:-2026}" CV_BATCH_ROWS="${CV_BATCH_ROWS:-1000}")
case $WH in
  native) env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONPATH="$TREE_NATIVE" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISO" "${COMMON[@]}" \
    timeout -k 30 "${CV_TIMEOUT:-2700}" taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PROG" "$WH" "$ARM" 2>&1 < /dev/null ;;
  jvm) env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE_JVM" "${COMMON[@]}" \
    timeout -k 30 "${CV_TIMEOUT:-2700}" taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$PROG" "$WH" "$ARM" 2>&1 < /dev/null ;;
  *) echo "run_one.sh: WHEEL must be jvm or native" >&2; exit 2;;
esac | grep -a -E "^(RESULT|CHECK|INFO |FINDING |PLAN )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

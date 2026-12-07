#!/usr/bin/env bash
# REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. run_one.sh ARM UNIT [HEAP]: ONE fresh process of reopen_ab.py (ARM A|Z = native wheel tree, B = JVM wheel tree; UNIT one of $UNITS_ALL in env.sh) on a fresh COPY of the template database
# ($TPL/<shape> -> $WORK/<unit>.<arm>/db; cp -a then sync, both BEFORE the timed process and not timed), pinned to $CPUS (default 6,7). The copy is deleted afterwards. stdout = RESULT/CHECK/INFO lines + `INFO exit_code=N`.
# No HEAP: each wheel's default heap (JVM: no flag; native: the equal explicit -Xmx, env.sh). With HEAP (untimed d4 sidecar sweep, e.g. 512m): -Xmx<HEAP> on BOTH wheels. A run is killed after 900 s (an OOM thrash must not hold the lane).
# Env: CPUS, SCALE (dry runs: must equal the templates'), EXTRA_JVM / EXTRA_NATIVE (dry runs only: extra JVM flags / native isolate args; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; UNIT=$2; HEAP=${3:-}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && { [ -n "${EXTRA_JVM:-}" ] || [ -n "${EXTRA_NATIVE:-}" ]; } && { echo "run_one.sh: EXTRA_JVM/EXTRA_NATIVE are for dry runs only (the timed cores run the wheels' default heaps): refusing" >&2; exit 4; }
case " $UNITS_ALL " in *" $UNIT "*) ;; *) echo "run_one.sh: unknown unit $UNIT" >&2; exit 2;; esac
[ -n "$HEAP" ] && [ "$UNIT" != d4 ] && { echo "run_one.sh: a heap sweep run is d4 only" >&2; exit 2; }
SHAPE=${UNIT:0:2}; JE=(); WITH=(--with "numpy==$NP")
case $ARM in
  A|Z) TREE=$TREE_NAT; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="$NATIVE_XMX${EXTRA_NATIVE:+ $EXTRA_NATIVE}");;
  B)   TREE=$TREE_JVM; WITH+=(--with "JPype1==$JP"); [ -n "$HEAP" ] && JE=(ARCADEDB_JVM_ARGS="-Xmx$HEAP") || { [ -n "${EXTRA_JVM:-}" ] && JE=(ARCADEDB_JVM_ARGS="$EXTRA_JVM"); };;
  *) echo "run_one.sh: arm must be A, B or Z" >&2; exit 2;;
esac
[ "$ARM" != B ] && [ -n "$HEAP" ] && JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="-Xmx$HEAP")
RUN=$WORK/$UNIT.$ARM; rm -rf "${RUN:?}"; mkdir -p "$RUN" || exit 5
cp -a "$TPL/$SHAPE" "$RUN/db" || { echo "INFO exit_code=5 (copy of the template failed)"; exit 5; }
sync
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH ARCADEDB_VECTOR_PROVIDER=native "${JE[@]}" PYTHONPATH="$TREE" DB_PATH="$RUN/db" QUERIES="$TPL/d4.queries.json" SCALE="$SCALE" \
  timeout -k 10 900 taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$UNIT" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
echo "INFO exit_code=${PIPESTATUS[0]}"
rm -rf "${RUN:?}"

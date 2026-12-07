#!/usr/bin/env bash
# REMOVE WHEN: the which-package-ab-laptop study is finished. run_one.sh ARM UNIT: ONE fresh process of wb.py (ARM A|Z = native wheel tree, B = JVM wheel tree; UNIT one of $UNITS_ALL in env.sh), pinned to $CPUS (default 6,7).
# stdout = RESULT/CHECK/INFO lines. No heap flag (each wheel's default heap), no gate (run_ab.sh gates before). Env: CPUS, SCALE (dry runs: divides every size), EXTRA_JVM / EXTRA_NATIVE (dry runs only: extra JVM flags / native isolate
# args such as a heap cap under quiet_build; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; UNIT=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && { [ -n "${EXTRA_JVM:-}" ] || [ -n "${EXTRA_NATIVE:-}" ]; } && { echo "run_one.sh: EXTRA_JVM/EXTRA_NATIVE are for dry runs only (the timed cores run the wheels' default heaps): refusing" >&2; exit 4; }
JE=(); WITH=(--with "numpy==$NP")
case $ARM in
  A|Z) TREE=$TREE_NAT; [ -n "${EXTRA_NATIVE:-}" ] && JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="$EXTRA_NATIVE");;
  B)   TREE=$TREE_JVM; WITH+=(--with "JPype1==$JP"); [ -n "${EXTRA_JVM:-}" ] && JE=(ARCADEDB_JVM_ARGS="$EXTRA_JVM");;
  *) echo "run_one.sh: arm must be A, B or Z" >&2; exit 2;;
esac
mkdir -p "$WORK/$UNIT.$ARM"
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$UNIT.$ARM" SCALE="${SCALE:-1}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$UNIT" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

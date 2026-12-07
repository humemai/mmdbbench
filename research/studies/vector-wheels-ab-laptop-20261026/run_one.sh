#!/usr/bin/env bash
# REMOVE WHEN: the vector-wheels-ab-laptop study is finished. run_one.sh ARM UNIT: ONE fresh process of vec.py (ARM A|Z = native wheel tree, B = JVM wheel tree; UNIT one of $UNITS_ALL in env.sh), pinned to $CPUS (default 6,7).
# ARM A|Z = native wheel, default provider (jvector's scalar DefaultVectorizationProvider, forced by the engine in every image); H = the SAME native wheel with ARCADEDB_VECTOR_PROVIDER=native (jvector's Highway library through GraalVM C interop; amendment 2026-10-30). stdout = RESULT/CHECK/INFO lines. Heap: JVM arm = the wheel's default (no flag); native arms = the equal explicit -Xmx (env.sh NATIVE_XMX_MIB); no gate (run_ab.sh gates before). Env: CPUS, SCALE (dry runs: divides N and the query counts),
# EXTRA_JVM / EXTRA_NATIVE (dry runs only: an explicit heap cap for the JVM / the native isolate under quiet_build's memory scope; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; UNIT=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && { [ -n "${EXTRA_JVM:-}" ] || [ -n "${EXTRA_NATIVE:-}" ]; } && { echo "run_one.sh: EXTRA_JVM/EXTRA_NATIVE are for dry runs only (the timed cores run the heaps of env.sh): refusing" >&2; exit 4; }
JE=(); WITH=(--with "numpy==$NP")
case $ARM in
  A|Z) TREE=$TREE_NAT; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="${EXTRA_NATIVE:--Xmx${NATIVE_XMX_MIB}m}" ARCADEDB_VECTOR_PROVIDER=default);;   # 2026-11-01: explicit scalar, since bindings #154 an unset provider means Highway where libjvector ships
  H)   TREE=$TREE_NAT; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="${EXTRA_NATIVE:--Xmx${NATIVE_XMX_MIB}m}" ARCADEDB_VECTOR_PROVIDER=native);;
  B)   TREE=$TREE_JVM; WITH+=(--with "JPype1==$JP"); [ -n "${EXTRA_JVM:-}" ] && JE=(ARCADEDB_JVM_ARGS="$EXTRA_JVM");;
  *) echo "run_one.sh: arm must be A, B, Z or H" >&2; exit 2;;
esac
mkdir -p "$WORK/$UNIT.$ARM"
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_VECTOR_PROVIDER -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$UNIT.$ARM" SIFT_DIR="$SIFT_DIR" SCALE="${SCALE:-1}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$UNIT" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

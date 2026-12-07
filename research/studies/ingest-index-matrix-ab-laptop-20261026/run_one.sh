#!/usr/bin/env bash
# REMOVE WHEN: the ingest-index-matrix-ab-laptop study is finished. run_one.sh WHEEL WL ARM: ONE fresh process of ingest_ab.py (WHEEL jvm|native, WL narrow|shuf|wide|vec|graph, ARM A|B|C|D|Z) on the pinned wheel tree (env.sh), pinned to $CPUS (default 6,7).
# Timed run: stdout = RESULT/CHECK/INFO lines (+ the engine's index-build log lines on the JVM wheel), no heap flag on the JVM wheel (the bindings' default), the explicit equal 50%-of-RAM flag on the native wheel (env.sh), no gate (run_ab.sh gates before).
# Env: CPUS, NARROW_N / WIDE_N / VEC_N / GRAPH_NV / GRAPH_NE (dry runs: smaller shapes), DRY_HEAP_MB (dry runs only: -Xmx for either wheel under quiet_build's scope; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; WH=$1; WL=$2; ARM=$3; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${DRY_HEAP_MB:-}" ] && { echo "run_one.sh: DRY_HEAP_MB is for dry runs only (the timed cores run the wheels' default heap): refusing" >&2; exit 4; }
mkdir -p "$WORK/$WH-$WL.$ARM"; D=(); P=(); JE=()
case $WH in
  jvm) TREE=$TREE_JVM; [ -n "${DRY_HEAP_MB:-}" ] && JE=(ARCADEDB_JVM_ARGS="-Xmx${DRY_HEAP_MB}m"); WITH=(--with "numpy==$NP" --with "JPype1==$JP");;
  native) TREE=$TREE_NATIVE; A=$NATIVE_ISOLATE_ARGS; [ -n "${DRY_HEAP_MB:-}" ] && A="-Xmx${DRY_HEAP_MB}m"; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="$A"); WITH=(--with "numpy==$NP");;
  *) echo "run_one.sh: WHEEL must be jvm or native" >&2; exit 2;;
esac
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" WANT_BACKEND="$WH" BENCH_WORK="$WORK/$WH-$WL.$ARM" \
  NARROW_N="${NARROW_N:-1000000}" WIDE_N="${WIDE_N:-1000000}" VEC_N="${VEC_N:-1000000}" GRAPH_NV="${GRAPH_NV:-200000}" GRAPH_NE="${GRAPH_NE:-500000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError|INFO +\[TypeIndexBuilder\] (Building unique index|Published sorted)"

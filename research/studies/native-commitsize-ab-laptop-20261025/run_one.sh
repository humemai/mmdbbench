#!/usr/bin/env bash
# REMOVE WHEN: the native-commitsize-ab-laptop study is finished. run_one.sh ARM WL [side]: ONE fresh process of commit_ab.py (ARM A|B|C|Z, WL docs|graph) on the pinned native wheel ($WHEEL, env.sh), pinned to $CPUS (default 6,7).
# Timed run: stdout = RESULT/CHECK/INFO lines, no GC logging, no gate (run_ab.sh gates before). `side`: an UNTIMED run with GC logging (SIDE_FLAGS); the full log goes to $WORK/side-logs/<wl>.<arm>.<tag>.log and
# `GCSUM {...}` (gcsum.py: young/full GCs, pause seconds, copied bytes = Survivor after + Old growth over the young GCs) is printed. Env: CPUS, TAG (side log name), DOCS_N, GRAPH_NV, GRAPH_NE (dry runs).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; WL=$2; SIDE=${3:-}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
ARGS=$ISOLATE_ARGS; out=/dev/null
if [ -n "$SIDE" ]; then ARGS="$ARGS $SIDE_FLAGS"; mkdir -p "$WORK/side-logs"; out=$WORK/side-logs/$WL.$ARM.${TAG:-0}.log; fi
mkdir -p "$WORK/$WL.$ARM"; s=$(date +%s.%N)
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ARGS" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$WL.$ARM" DOCS_N="${DOCS_N:-1000000}" GRAPH_NV="${GRAPH_NV:-200000}" GRAPH_NE="${GRAPH_NE:-500000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null \
  | { if [ -n "$SIDE" ]; then tee "$out"; else cat; fi; } | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
if [ -n "$SIDE" ]; then e=$(date +%s.%N); echo "GCSUM $(python3 -I "$H/gcsum.py" "$out" "$(python3 -c "print(round($e-$s,2))")")"; fi

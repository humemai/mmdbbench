#!/usr/bin/env bash
# REMOVE WHEN: the jvm-commitsize-ab-laptop study is finished. run_one.sh ARM WL [side]: ONE fresh process of commit_ab.py (ARM A|B|C|Z, WL docs|graph) on the pinned JVM wheel tree ($TREE, env.sh), pinned to $CPUS (default 6,7).
# Timed run: stdout = RESULT/CHECK/INFO lines, no GC logging, no heap flag (the bindings' default heap), no gate (run_ab.sh gates before). `side`: an UNTIMED run whose JVM writes its own GC log (-Xlog, env.sh GCLOG_SEL) to
# $WORK/side-logs/<wl>.<arm>.<tag>.gc.log; `GCSUM {...}` (gcsum.py: young and full pauses, pause seconds, copied bytes from G1's evacuation statistics) is printed. Env: CPUS, TAG (side log name), DOCS_N, GRAPH_NV, GRAPH_NE (dry runs),
# EXTRA_JVM (dry runs only: extra JVM flags such as a heap cap under quiet_build; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; WL=$2; SIDE=${3:-}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_JVM:-}" ] && { echo "run_one.sh: EXTRA_JVM is for dry runs only (the timed cores run the bindings' default heap): refusing" >&2; exit 4; }
JARGS=${EXTRA_JVM:-}; out=/dev/null
if [ -n "$SIDE" ]; then mkdir -p "$WORK/side-logs"; out=$WORK/side-logs/$WL.$ARM.${TAG:-0}.gc.log; rm -f "$out"; JARGS="$JARGS -Xlog:$GCLOG_SEL:file=$out"; fi
JE=(); [ -n "$JARGS" ] && JE=(ARCADEDB_JVM_ARGS="$JARGS")
mkdir -p "$WORK/$WL.$ARM"; s=$(date +%s.%N)
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$WL.$ARM" DOCS_N="${DOCS_N:-1000000}" GRAPH_NV="${GRAPH_NV:-200000}" GRAPH_NE="${GRAPH_NE:-500000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
if [ -n "$SIDE" ]; then e=$(date +%s.%N); echo "GCSUM $(python3 -I "$H/gcsum.py" "$out" "$(python3 -c "print(round($e-$s,2))")")"; fi

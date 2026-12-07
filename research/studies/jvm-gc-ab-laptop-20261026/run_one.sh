#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gc-ab-laptop study is finished. run_one.sh ARM WL [side]: ONE fresh process of gc_ab.py (ARM A|B|C|D|Z, WL docs|graph|read) on the pinned JVM wheel tree ($TREE, env.sh), pinned to $CPUS (default 6,7), the arm's collector flags
# (env.sh arm_flags) in ARCADEDB_JVM_ARGS, nothing else changed. Timed run: stdout = RESULT/CHECK/INFO lines, no GC logging, no heap flag. `side`: an UNTIMED run whose JVM also writes its own log (-Xlog, env.sh GCLOG_SEL) to
# $WORK/side-logs/<wl>.<arm>.<tag>.gc.log; `GCSUM {...}` (gcsum.py: every pause of every collector from the safepoint log, System.gc() count) is printed. read: the template database is copied to $WORK/read.<arm>/db first (outside the process).
# A JVM "VM warning" line (an ignored or deprecated flag, e.g. ZGenerational) turns the run into CHECK FAILED. Env: CPUS, TAG (side log name), DOCS_N, GRAPH_NV, GRAPH_NE, READ_NPT/READ_NHOP/READ_NGRP/READ_NVEC (dry runs), EXTRA_JVM (dry runs only: refused on cores 6,7).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; WL=$2; SIDE=${3:-}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_JVM:-}" ] && { echo "run_one.sh: EXTRA_JVM is for dry runs only (the timed cores run the bindings' default heap): refusing" >&2; exit 4; }
JARGS=$(arm_flags "$ARM") || { echo "run_one.sh: unknown arm $ARM" >&2; exit 2; }
[ -n "${EXTRA_JVM:-}" ] && JARGS="$JARGS $EXTRA_JVM"; out=/dev/null
if [ -n "$SIDE" ]; then mkdir -p "$WORK/side-logs"; out=$WORK/side-logs/$WL.$ARM.${TAG:-0}.gc.log; rm -f "$out"; JARGS="$JARGS -Xlog:$GCLOG_SEL:file=$out"; fi
JARGS=$(echo $JARGS); JE=(); [ -n "$JARGS" ] && JE=(ARCADEDB_JVM_ARGS="$JARGS")
W=$WORK/$WL.$ARM; mkdir -p "$W"
if [ "$WL" = read ]; then rm -rf "$W/db"; cp -a "$TPL/db" "$W/db" || { echo "run_one.sh: copying the template failed" >&2; exit 3; }; fi
s=$(date +%s.%N)
TXT=$(env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" BENCH_WORK="$W" READ_DB="$W/db" TPL_MANIFEST="$TPL/manifest.json" \
  DOCS_N="${DOCS_N:-1000000}" GRAPH_NV="${GRAPH_NV:-200000}" GRAPH_NE="${GRAPH_NE:-500000}" READ_NPT="${READ_NPT:-20000}" READ_NHOP="${READ_NHOP:-3000}" READ_NGRP="${READ_NGRP:-20}" READ_NVEC="${READ_NVEC:-3000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError|VM warning")
if printf '%s\n' "$TXT" | grep -a -q "VM warning"; then TXT=$(printf '%s\n' "$TXT" | grep -a -v "^CHECK ok"; echo "CHECK FAILED $WL vm-warning: a JVM flag was ignored or warned about"); fi
printf '%s\n' "$TXT"
rm -rf "$W/db"
if [ -n "$SIDE" ]; then e=$(date +%s.%N); echo "GCSUM $(python3 -I "$H/gcsum.py" "$out" "$(python3 -c "print(round($e-$s,2))")")"; fi

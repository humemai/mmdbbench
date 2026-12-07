#!/usr/bin/env bash
# REMOVE WHEN: the index-types-read-ab-laptop study is finished. run_one.sh WHEEL ARM: ONE fresh process of read_ab.py (WHEEL jvm|native, ARM A|B|C|D|E|F|Z) on the pinned wheel tree (env.sh) and a COPY of the template database of the arm's kind, pinned to $CPUS (default 6,7).
# The copy (cp -a + sync, untimed and before the process starts) is deleted afterwards; the template itself is never opened. Timed run: stdout = RESULT/CHECK/INFO/PLAN lines, no heap flag on the JVM wheel (the bindings' default), the explicit equal 50%-of-RAM flag on the native wheel (env.sh), no gate (run_ab.sh gates before).
# Env: CPUS, READ_N, READ_QUICK, TPL (dry runs: smaller N), DRY_HEAP_MB (dry runs only: -Xmx for either wheel under quiet_build's scope; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; WH=$1; ARM=$2; CPUS=${CPUS:-6,7}; KD=$(kind_of "$ARM")
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${DRY_HEAP_MB:-}" ] && { echo "run_one.sh: DRY_HEAP_MB is for dry runs only (the timed cores run the wheels' default heap): refusing" >&2; exit 4; }
[ -d "$TPL/$WH-$KD" ] && [ -s "$TPL/$WH-$KD.json" ] || { echo "run_one.sh: template $TPL/$WH-$KD missing (tpl.sh builds it)" >&2; exit 5; }
W=$WORK/$WH.$ARM; rm -rf "$W"; mkdir -p "$W"; cp -a "$TPL/$WH-$KD" "$W/db" && sync || { echo "run_one.sh: copy failed" >&2; rm -rf "$W"; exit 5; }
JE=(); case $WH in
  jvm) TREE=$TREE_JVM; [ -n "${DRY_HEAP_MB:-}" ] && JE=(ARCADEDB_JVM_ARGS="-Xmx${DRY_HEAP_MB}m"); WITH=(--with "numpy==$NP" --with "JPype1==$JP");;
  native) TREE=$TREE_NATIVE; A=$NATIVE_ISOLATE_ARGS; [ -n "${DRY_HEAP_MB:-}" ] && A="-Xmx${DRY_HEAP_MB}m"; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="$A"); WITH=(--with "numpy==$NP");;
  *) echo "run_one.sh: WHEEL must be jvm or native" >&2; rm -rf "$W"; exit 2;;
esac
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" WANT_BACKEND="$WH" BENCH_DB="$W/db" TPL_INFO="$TPL/$WH-$KD.json" READ_N="$N" READ_QUICK="${READ_QUICK:-0}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO |PLAN )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
rm -rf "$W"; exit 0

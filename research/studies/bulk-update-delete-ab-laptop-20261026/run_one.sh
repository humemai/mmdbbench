#!/usr/bin/env bash
# REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. run_one.sh WHEEL WL ARM: ONE fresh process of bulk_ab.py (WHEEL jvm|native, WL upd|del, ARM A|B|C|D|E|Z|F|G|H) on a fresh COPY of that wheel's template database, on the pinned wheel tree
# (env.sh), pinned to $CPUS (default 6,7). The copy (cp -a, then sync) happens here BEFORE the Python process starts and is not timed (bulk_ab.py times only its own pattern + db.close()). Timed run: stdout = RESULT/CHECK/INFO lines, no heap flag on
# the JVM wheel (the bindings' default), the explicit equal 50%-of-RAM flag on the native wheel (env.sh), no gate (run_ab.sh gates before).
# Env: CPUS, TPL_ROOT / TPL_N (the template; dry runs use small ones), CHUNK, LOOP_ROWS (env.sh), DRY_HEAP_MB (dry runs only: -Xmx for either wheel under quiet_build's scope; refused on the timed cores).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; WH=$1; WL=$2; ARM=$3; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${DRY_HEAP_MB:-}" ] && { echo "run_one.sh: DRY_HEAP_MB is for dry runs only (the timed cores run the wheels' default heap): refusing" >&2; exit 4; }
case $WH in
  jvm) TREE=$TREE_JVM; JE=(); [ -n "${DRY_HEAP_MB:-}" ] && JE=(ARCADEDB_JVM_ARGS="-Xmx${DRY_HEAP_MB}m"); WITH=(--with "numpy==$NP" --with "JPype1==$JP");;
  native) TREE=$TREE_NATIVE; A=$NATIVE_ISOLATE_ARGS; [ -n "${DRY_HEAP_MB:-}" ] && A="-Xmx${DRY_HEAP_MB}m"; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="$A"); WITH=(--with "numpy==$NP");;
  *) echo "run_one.sh: WHEEL must be jvm or native" >&2; exit 2;;
esac
W=$WORK/$WH-$WL.$ARM; rm -rf "$W"; mkdir -p "$W" || exit 1
[ -s "$TPL_ROOT/$WH/manifest.json" ] || { echo "run_one.sh: template $TPL_ROOT/$WH missing" >&2; exit 5; }
taskset -c "$CPUS" cp -a "$TPL_ROOT/$WH/db" "$W/db" || { rm -rf "$W"; exit 5; }
sync
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" WANT_BACKEND="$WH" BENCH_DB="$W/db" TPL_N="$TPL_N" CHUNK="$CHUNK" LOOP_ROWS="$LOOP_ROWS" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" "${WITH[@]}" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
rm -rf "$W"

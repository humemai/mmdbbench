#!/usr/bin/env bash
# run_one.sh WHEEL WL ARM N: ONE fresh process of bulk_ab.py (WHEEL native|jvm, WL upd|del, ARM A..H) on a fresh copy of that wheel's template database
# of N rows (made by make_template). The copy is made here, before the Python process starts, and is not timed. stdout: the RESULT/CHECK/INFO lines.
# Env: STUDY_WORK (scratch, default work/ here), CPUS (pin, default: the lane's cores HUMEM_HOST_CPUS).
set -u
H="$(cd "$(dirname "$0")" && pwd)"
. "$H/config.env"
WH="$1"; WL="$2"; ARM="$3"; N="$4"
WORK="${STUDY_WORK:-$H/work}"
CPUS="${CPUS:-${HUMEM_HOST_CPUS:?HUMEM_HOST_CPUS or CPUS must name the cores}}"
case "$WH" in
native) F="$H/wheels/$NATIVE_WHEEL"; SHA="$NATIVE_SHA"; HEAPENV=ARCADEDB_NATIVE_ISOLATE_ARGS; WITH=(--with "numpy==$NUMPY") ;;
jvm) F="$H/wheels/$JVM_WHEEL"; SHA="$JVM_SHA"; HEAPENV=ARCADEDB_JVM_ARGS; WITH=(--with "numpy==$NUMPY") ;;
*) echo "run_one.sh: WHEEL must be native or jvm" >&2; exit 2 ;;
esac
[ "$(sha256sum "$F" | cut -d' ' -f1)" = "$SHA" ] || { echo "run_one.sh: $F has another sha256 than config.env" >&2; exit 4; }
if [ "${MAKE_TEMPLATE:-0}" = 1 ]; then
    T="$WORK/tpl-$WH-$N"; rm -rf "$T"; mkdir -p "$T"
    env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "$HEAPENV=-Xmx${HEAP_MB}m" WANT_BACKEND="$WH" TPL_N="$N" \
        taskset -c "$CPUS" uv run --no-project --python "$PYV" "${WITH[@]}" --with "$F" python "$H/tpl_build.py" "$T/db" 2>&1 < /dev/null | grep -a -E '^TEMPLATE|^Traceback|Error|Exception'
    exit "${PIPESTATUS[0]}"
fi
T="$WORK/tpl-$WH-$N"
[ -s "$T/manifest.json" ] || { echo "run_one.sh: template $T is missing" >&2; exit 5; }
W="$WORK/run-$WH-$WL-$ARM"; rm -rf "$W"; mkdir -p "$W"
taskset -c "$CPUS" cp -a "$T/db" "$W/db" || { rm -rf "$W"; exit 5; }
sync
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "$HEAPENV=-Xmx${HEAP_MB}m" WANT_BACKEND="$WH" BENCH_DB="$W/db" TPL_N="$N" CHUNK="$CHUNK" LOOP_ROWS=0 \
    taskset -c "$CPUS" uv run --no-project --python "$PYV" "${WITH[@]}" --with "$F" python "$H/bulk_ab.py" "$WL" "$ARM" 2>&1 < /dev/null \
    | grep -a -E '^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError'
rc="${PIPESTATUS[0]}"
rm -rf "$W"
exit "$rc"

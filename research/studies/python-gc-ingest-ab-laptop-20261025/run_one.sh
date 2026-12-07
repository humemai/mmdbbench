#!/usr/bin/env bash
# REMOVE WHEN: the python-gc-ingest-ab-laptop study is finished. run_one.sh KIND ARM: ONE fresh process of gc_ab.py (KIND jvm|native, ARM A|B|C|Z) on the pinned tree of that arm (env.sh tree_of), pinned to $CPUS (default 6,7).
# stdout = RESULT/CHECK/INFO lines. No gate (run_ab.sh gates before). Env: CPUS, DOCS_N, SLICE (dry runs: smaller). Never times by itself: on the timed cores 6,7 this script refuses to start without CS_FROM_RUN_AB=1 (exit 4),
# which only run_ab.sh (night_take lock, night_arm_gate) exports.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; KIND=$1; ARM=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
TREE=$(tree_of "$KIND" "$ARM"); mkdir -p "$WORK/$KIND.$ARM"
if [ "$KIND" = jvm ]; then
  EXTRA=(ARCADEDB_JVM_ARGS="$JVM_HEAP"); WITH=(--with "JPype1==$JP")
else
  EXTRA=(ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS"); WITH=()
fi
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH "${EXTRA[@]}" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$KIND.$ARM" DOCS_N="${DOCS_N:-500000}" SLICE="${SLICE:-100000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" "${WITH[@]}" python "$PROG" "$KIND" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

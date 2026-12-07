#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. run_one.sh ARM WL: ONE fresh process of opt_ab.py (WL warm | ingest) on the Python tree of the pinned native wheel, with ARCADEDB_NATIVE_LIB = the arm's image (env.sh arm_img),
# pinned to $CPUS (default 6,7). Stdout = RESULT/CHECK/INFO lines. Never times by itself: run_ab.sh (shared timed lock, night_arm_gate) is the only caller on cores 6,7 and exports OPT_FROM_RUN_AB=1; without it cores 6,7 are refused (exit 4).
# Also the runner of train.sh (ARM I = the instrumented image, cores 14,15, env OPT_SEED / OPT_TEARDOWN / size knobs). Env: CPUS, OPT_SEED, OPT_TEARDOWN, WARM_* / DOCS_N / GRAPH_NV / GRAPH_NE (opt_ab.py).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; WL=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${OPT_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
LIB=$(arm_img "$ARM")/libarcadedb.so; [ -s "$LIB" ] || { echo "run_one.sh: no image $LIB" >&2; exit 1; }
mkdir -p "$WORK/$WL.$ARM"
env -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$LIB" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$WL.$ARM" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PROG" "$WL" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

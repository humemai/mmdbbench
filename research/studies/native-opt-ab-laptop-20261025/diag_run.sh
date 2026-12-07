#!/usr/bin/env bash
# REMOVE WHEN: the native-opt-ab-laptop study is finished. diag_run.sh (2026-10-31): runs diag_counts.py on arm A's image exactly as run_one.sh runs a
# workload (same env, image, Python, numpy), at N=200000 (two insert_many chunks) and N=1000000 (ten). Untimed: a MEASURE-QUEUE line (quiet_build pins the cores).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
LIB=$(arm_img A)/libarcadedb.so; [ -s "$LIB" ] || { echo "diag_run.sh: no image $LIB" >&2; exit 1; }
for n in 200000 1000000; do
  W="$WORK/diag.$n"; rm -rf "${W:?}"; mkdir -p "$W"
  env -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$LIB" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" BENCH_WORK="$W" \
    uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$H/diag_counts.py" "$n" 2>&1 < /dev/null \
    | grep -a -o -E "DIAG .*|Traceback.*|[A-Za-z.]*(Error|Exception).*"   # -o, not ^: an engine log line without a newline can precede DIAG on the same line
done

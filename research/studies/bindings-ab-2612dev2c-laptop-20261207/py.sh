#!/usr/bin/env bash
# Kit bindings-ab-2612dev2c-laptop-20261207. uv is offline when run_ab.sh exports UV_OFFLINE=1 (it does when the uv cache holds every dependency).
# py.sh PROG.py args...: ONE fresh process of a program of prog/ on the pinned package tree (env.sh), PACKAGE=jvm|native (set by pair_ab.sh). No gate, no pinning here (pair_ab.sh does both); stdout+stderr as the program prints them.
# Refuses (exit 3, reason on stderr) a missing tree, so a run can never fall back to another interpreter or package (the cp312-wheel-under-cp314 incident of 2026-10-23 timed 135 empty pairs on mini).
# Heap: both packages get the same explicit -Xmx$KIT_HEAP (env.sh). Env: PACKAGE, DRY_HEAP_MB (dry runs only: -Xmx for either package instead; refused outside a dry run, i.e. on every timed lane), BENCH_WORK, BENCH_DBS.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
: "${PACKAGE:?set PACKAGE=jvm|native}"
JE=()
case $PACKAGE in
  jvm) TREE=$TREE_JVM; WITH=(--with "numpy==$NP" --with "JPype1==$JP"); JE=(ARCADEDB_JVM_ARGS="$JVM_HEAP_ARGS"); [ -n "${DRY_HEAP_MB:-}" ] && JE=(ARCADEDB_JVM_ARGS="-Xmx${DRY_HEAP_MB}m");;
  native) TREE=$TREE_NATIVE; WITH=(--with "numpy==$NP"); A=$NATIVE_ISOLATE_ARGS; [ -n "${DRY_HEAP_MB:-}" ] && A="-Xmx${DRY_HEAP_MB}m"; JE=(ARCADEDB_NATIVE_ISOLATE_ARGS="$A");;
  *) echo "py.sh REFUSED: PACKAGE must be jvm or native" >&2; exit 3;;
esac
[ -d "$TREE/arcadedb" ] || { echo "py.sh REFUSED: $TREE/arcadedb does not exist (run prep.sh)" >&2; exit 3; }
[ -z "${DRY_HEAP_MB:-}" ] || [ "${KIT_DRYRUN:-0}" = 1 ] || { echo "py.sh REFUSED: DRY_HEAP_MB is for dry runs only (the timed cores run the KIT_HEAP heap of config.env)" >&2; exit 4; }
[ -z "${PY_CHECK_ONLY:-}" ] || exit 0
WITH+=(--with "pandas==$PD" --with "polars==$PL" --with "pyarrow==$PA" --with "psutil==$PS")
export BENCH_DBS=${BENCH_DBS:-$BASE/dbs-$PACKAGE} BENCH_WORK=${BENCH_WORK:-$BASE/work-$PACKAGE}
cd "$PROG" && exec env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH "${JE[@]}" PYTHONPATH="$TREE" WANT_BACKEND="$PACKAGE" \
  uv run --no-project --python "$PYV" "${WITH[@]}" python "$@"

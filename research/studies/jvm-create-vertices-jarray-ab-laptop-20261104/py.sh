#!/usr/bin/env bash
# REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study is finished. py.sh PROG.py args...: run a program of this folder on the unzipped wheel $TREE (the caller's; run_one.sh sets it from the arm: the tree goes on PYTHONPATH, see env.sh), project rule: uv only.
# CPUS is required (no default, so a by-hand call cannot land on the timed pair). Copy of ../jvm-readpath-glue-ab-laptop-20261103/py.sh.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; mkdir -p "$WORK0/cwd" "$BENCH_WORK"; cd "$WORK0/cwd" || exit 1
P=$1; shift
exec env -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_JVM_ARGS -u JAVA_TOOL_OPTIONS -u _JAVA_OPTIONS -u JDK_JAVA_OPTIONS PYTHONPATH="${TREE:?TREE is required}" EXPECT_TREE="$TREE" \
  taskset -c "${CPUS:?CPUS is required (run_one.sh passes it; never default to the timed pair)}" nice -n "${NICE:-0}" \
  uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$H/$P" "$@"

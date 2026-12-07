#!/usr/bin/env bash
# REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study is finished. py.sh PROG.py args...: run a program of this folder on the unzipped wheel $TREE (the caller's; run_one.sh and the probe set it from the arm: the tree goes on PYTHONPATH, see env.sh), project rule: uv only.
# CPUS is required (no default, so a by-hand call cannot land on the timed pair). CX_JVM_ARGS (optional, the probe only: -Xmx and the async-profiler agent) becomes ARCADEDB_JVM_ARGS; unset in the timed study, which runs the wheel's own JVM defaults.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; mkdir -p "$WORK0/cwd" "$BENCH_WORK"; cd "$WORK0/cwd" || exit 1
P=$1; shift
EA=(); [ -n "${CX_JVM_ARGS:-}" ] && EA=("ARCADEDB_JVM_ARGS=$CX_JVM_ARGS")
exec env -u PYTHONPATH -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_JVM_ARGS -u JAVA_TOOL_OPTIONS -u _JAVA_OPTIONS -u JDK_JAVA_OPTIONS "${EA[@]}" PYTHONPATH="${TREE:?TREE is required}" EXPECT_TREE="$TREE" \
  taskset -c "${CPUS:?CPUS is required (run_one.sh passes it; never default to the timed pair)}" nice -n "${NICE:-0}" \
  uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$H/$P" "$@"

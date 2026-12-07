#!/usr/bin/env bash
# REMOVE WHEN: the jvm-flags-ab-laptop study is finished. py.sh PROG.py args...: run a program of this folder on the pinned wheel (env.sh), project rule: uv only. CPUS (required: no default, so a by-hand call cannot land on the timed pair) and ARCADEDB_JVM_ARGS come from the caller. cwd is outside the repo (the engine may write ./log there).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; mkdir -p "$WORK0/cwd" "$BENCH_WORK"; cd "$WORK0/cwd" || exit 1
P=$1; shift
exec env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u JAVA_TOOL_OPTIONS -u _JAVA_OPTIONS -u JDK_JAVA_OPTIONS taskset -c "${CPUS:?CPUS is required (run_one.sh passes it; never default to the timed pair)}" nice -n "${NICE:-0}" \
  uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$WHEEL" python "$H/$P" "$@"

#!/usr/bin/env bash
# REMOVE WHEN: the openj9-ab-laptop study is finished. py.sh ARM PROG.py args...: run a program of this folder with the arm's wheel tree on PYTHONPATH. Project rule: uv only. ARCADEDB_JVM_ARGS and CPUS come from the caller. Unset: every backend/native variable. Child of run_ab.sh, which holds the shared timed lock (night_take) for every round.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; ARM=$1; shift; PROG=$1; shift; mkdir -p "$BASE/work/cwd"; cd "$BASE/work/cwd" || exit 1   # cwd outside the repo: the engine writes ./log/ there
exec env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS PYTHONPATH="$TREE/$ARM" taskset -c "${CPUS:-6,7}" nice -n "${NICE:-0}" \
  uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" python "$H/$PROG" "$@"

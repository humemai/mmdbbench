#!/usr/bin/env bash
# REMOVE WHEN: the insert-many-temporal-ab-laptop study is finished. run_one.sh ARM KIND: ONE fresh process of temporal_ab.py (ARM A|B|Z, KIND jvm|native) on the arm's tree (A and Z: the shipped wheel unzipped; B: the same plus patches/), pinned to $CPUS (default 6,7).
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on cores 6,7 this script refuses without it (exit 4). Env: CPUS, DOCS_N, DOCS_SLICE (dry runs).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; KIND=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $ARM in A|Z) T=$(tree_of "$KIND" A);; B) T=$(tree_of "$KIND" B);; *) echo "arm A|B|Z" >&2; exit 2;; esac
if [ "$KIND" = jvm ]; then E="ARCADEDB_JVM_ARGS=$JVM_ARGS"; W="--with jpype1==$JPYPE"; else E="ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS=$ISOLATE_ARGS"; W=""; fi
mkdir -p "$WORK/$KIND.$ARM"
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH $E PYTHONPATH="$T" BENCH_WORK="$WORK/$KIND.$ARM" DOCS_N="${DOCS_N:-300000}" DOCS_SLICE="${DOCS_SLICE:-100000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" $W python "$PROG" "$KIND" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

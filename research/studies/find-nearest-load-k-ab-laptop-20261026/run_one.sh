#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. run_one.sh ARM CELL: ONE fresh process of fnk.py (ARM A|B|Z, CELL sift128|dbp1536) on the arm's tree (A and Z: tree A; B: tree B), pinned to $CPUS (default 6,7).
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on cores 6,7 this script refuses without it (exit 4). Env: CPUS, SCALE and EXTRA_JVM (dry runs only).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; CELL=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock, night_take): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_JVM:-}" ] && { echo "run_one.sh: EXTRA_JVM is for dry runs only: refusing on cores 6,7" >&2; exit 4; }
case $ARM in A|Z) T=$(tree_of A);; B) T=$(tree_of B);; *) echo "arm A|B|Z" >&2; exit 2;; esac
E="FNK_X=1"; [ -n "${EXTRA_JVM:-}" ] && E="ARCADEDB_JVM_ARGS=$EXTRA_JVM"
mkdir -p "$WORK/$CELL.$ARM"
env -u PYTHONPATH $E PYTHONPATH="$T" BENCH_WORK="$WORK/$CELL.$ARM" SCALE="${SCALE:-1}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "jpype1==$JP" python "$PROG" "$CELL" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO |DIGEST)|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

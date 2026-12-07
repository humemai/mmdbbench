#!/usr/bin/env bash
# REMOVE WHEN: the study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 202 and folded into DECISIONS. run_one.sh ARM: ONE fresh process of bench.py (ARM A|B|Z) pinned to $CPUS (default 6,7) on the arm's tree.
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses without it (exit 4). Env: CPUS, NP (dry runs shrink the op count). RAW=<file>: unfiltered output also written there.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $ARM in A|Z) TREE=$TREE_A; FSHA=$FILE_SHA_A;; B) TREE=$TREE_B; FSHA=$FILE_SHA_B;; *) echo "ARM must be A, B or Z" >&2; exit 2;; esac
W=$WORK/$ARM; rm -rf "$W"; mkdir -p "$W"
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" EXPECT_TREE="$TREE" EXPECT_FILE_SHA="$FSHA" BENCH_DB="$W" NP="${NP:-20000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" python "$PROG" "$ARM" 2>&1 < /dev/null | tee "${RAW:-/dev/null}" | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
rm -rf "$W"

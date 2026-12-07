#!/usr/bin/env bash
# REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study is finished. run_one.sh ARM: ONE fresh process of save_echo_ab.py (ARM A|B|Z) on the native build, pinned to $CPUS (default 6,7), on the arm's tree (A and Z: $TREE_A, the main CI wheel unzipped with PR 194's records.py and database.py; B: $TREE_B, the same with PR 246's records.py).
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4). Env: CPUS, K, SAVE_N, MED_N, INS_N, FIRST_N (dry runs: smaller shapes), RAW=<file> (the unfiltered output, tracebacks in full).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=${1:-}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $ARM in A|Z) TREE=$TREE_A; RSHA=$RECORDS_A;; B) TREE=$TREE_B; RSHA=$RECORDS_B;; *) echo "ARM must be A, B or Z" >&2; exit 2;; esac
W=$WORK/$ARM; rm -rf "$W"; mkdir -p "$W"
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" BENCH_WORK="$W" EXPECT_RECORDS_SHA="$RSHA" EXPECT_DATABASE_SHA="$DATABASE_A" K="${K:-1000}" SAVE_N="${SAVE_N:-20000}" MED_N="${MED_N:-4000}" INS_N="${INS_N:-4000}" FIRST_N="${FIRST_N:-20000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$PROG" "$ARM" 2>&1 < /dev/null | tee "${RAW:-/dev/null}" | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
rm -rf "$W"

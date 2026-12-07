#!/usr/bin/env bash
# REMOVE WHEN: the native-streaming-ab-laptop-20261104 study is finished. run_one.sh ARM: ONE fresh process of sb_ab.py run (ARM A|B|Z) on the native build, pinned to $CPUS (default 6,7), on the arm's tree (A and Z: $TREE_A, the main CI wheel unzipped; B: $TREE_B, the same plus PR 242's database.py), on a fresh copy of the template database.
# The copy (cp -r of $TMPL/db into $WORK/ARM/db, then sync) happens BEFORE the process starts and is not timed; it is removed afterwards.
# Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4). Env: CPUS, RAW=<file> (the unfiltered output, tracebacks in full).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $ARM in A|Z) TREE=$TREE_A; DSHA=$DATABASE_A;; B) TREE=$TREE_B; DSHA=$DATABASE_B;; *) echo "ARM must be A, B or Z" >&2; exit 2;; esac
[ -d "$TMPL/db" ] || { echo "run_one.sh: no template database at $TMPL/db (prep.sh builds it)" >&2; exit 1; }
W=$WORK/$ARM; rm -rf "${W:?}"; mkdir -p "$W"; cp -r "$TMPL/db" "$W/db" || exit 1; sync
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" BENCH_WORK="$W" SB_DB="$W/db" SB_ROWS="$SB_ROWS" EXPECT_DATABASE_SHA="$DSHA" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$PROG" run "$ARM" 2>&1 < /dev/null | tee "${RAW:-/dev/null}" | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
rm -rf "${W:?}"

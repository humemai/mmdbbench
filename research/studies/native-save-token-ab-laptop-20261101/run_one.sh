#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished and its verdict is posted on the ArcadeData/arcadedb-python issue and PR of the save() lost-update fix and folded into DECISIONS. run_one.sh ARM: ONE fresh process of read_cost.py (ARM A|B|Z) pinned to $CPUS (default 6,7): copy the three pinned databases to the arm's work directory (on the same cores,
# before the process starts), run the figures on the arm's tree (A and Z: $TREE_A, B: $TREE_B), print RESULT/CHECK/INFO lines. Never times by itself: run_ab.sh (night_take lock, night_arm_gate) is the only caller and exports
# CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4). Env: CPUS, NP, NT, NS, NJ (dry runs shrink the op counts).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $ARM in A|Z) TREE=$TREE_A;; B) TREE=$TREE_B;; *) echo "ARM must be A, B or Z" >&2; exit 2;; esac
W=$WORK/$ARM; rm -rf "$W"; mkdir -p "$W"
taskset -c "$CPUS" cp -r "$DBS/docs_small" "$DBS/docs_medium" "$DBS/graph" "$W/" || { echo "copy of the databases failed"; exit 1; }
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" BENCH_DB="$W" NP="${NP:-30000}" NT="${NT:-3000}" NS="${NS:-60}" NJ="${NJ:-100}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP_" python "$PROG" "$ARM" 2>&1 < /dev/null | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
rm -rf "$W"

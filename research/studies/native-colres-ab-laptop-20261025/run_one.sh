#!/usr/bin/env bash
# REMOVE WHEN: the native-colres-ab-laptop study is finished. run_one.sh ARM: ONE fresh process of cr_ab.py (ARM A|B|Z) on the pinned image ($LIB) and Python tree ($TREE), env.sh, pinned to $CPUS (default 6,7), over the database copy
# $DB_PATH that run_ab.sh made from the template. A and Z set ARCADEDB_NATIVE_COLRES=0, B leaves it unset: the ONLY difference between the arms. Stdout = RESULT/CHECK/INFO lines.
# Never times by itself: run_ab.sh (sources ../laptop-night-queue-20261022/night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
# Env: CPUS, DB_PATH (required), SCALE (dry runs).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $ARM in A|Z) NB=(ARCADEDB_NATIVE_COLRES=0);; B) NB=();; *) echo "run_one.sh: ARM must be A, B or Z" >&2; exit 2;; esac
mkdir -p "$WORK"; cd "$WORK" || exit 1   # the engine's log/ directory lands here, not in the notes repo
env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH -u ARCADEDB_NATIVE_COLRES -u ARCADEDB_NATIVE_COLRES_MIN -u ARCADEDB_NATIVE_NEXT_BIN ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$LIB" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$TREE" DB_PATH="$DB_PATH" SCALE="${SCALE:-1}" EXPECT_DIGEST="$EXPECT_DIGEST" "${NB[@]}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "jpype1==$JP" python "$PROG" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-default-ab-laptop study is finished. run_one.sh ARM MODE [DBPATH]: ONE fresh process of aot_ab.py (ARM A | Z = ARCADEDB_AOT unset, the shipped default; B = ARCADEDB_AOT=1 with the study's trained cache;
# MODE cold | steady | train | mkdb), pinned to $CPUS (default 6,7), on the pinned wheel tree (env.sh). Prints the RESULT/CHECK/INFO lines. Never times by itself: on cores 6,7 only through run_ab.sh (it sources night_lib.sh and holds night_take, the shared timed lock; it exports CS_FROM_RUN_AB=1).
# cold copies the cold DB to a fresh directory first (inside the process, aot_ab.py). TRAIN_AOT=1 (prep.sh): MODE train/cold with ARCADEDB_AOT=1 and the study's cache whatever the ARM (used to train and promote).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; MODE=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $ARM in A|Z) AOT=0;; B) AOT=1;; *) echo "arm A|B|Z"; exit 2;; esac
[ "${TRAIN_AOT:-}" = 1 ] && AOT=1
mkdir -p "$WORK/$ARM"; PATHARG=${3:-$COLDDB}
if [ "$AOT" = 1 ]; then ENVA=(ARCADEDB_AOT=1 ARCADEDB_AOT_CACHE="$CACHE" EXPECT_AOT=${EXPECT_AOT:-1}); else ENVA=(EXPECT_AOT=0); fi
env -u ARCADEDB_AOT -u ARCADEDB_AOT_CACHE -u PYTHONPATH -u ARCADEDB_JVM_ARGS "${ENVA[@]}" ARCADEDB_JVM_ARGS="$HEAP_ARGS" PYTHONPATH="$TREE" BENCH_WORK="$WORK/$ARM" \
  DOCS_N="${DOCS_N:-300000}" LK="${LK:-100000}" CY="${CY:-5000}" CYW="${CYW:-500}" NV="${NV:-20000}" NE="${NE:-60000}" CNV="${CNV:-5000}" CNE="${CNE:-15000}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "JPype1==$JP" python "$PROG" "$MODE" "$PATHARG" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

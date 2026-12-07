#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. run_one_x.sh LINE ARM UNIT (LINE vec | wb): ONE fresh process of vec.py (vec128 vec768 vec1536) or wb.py (the which-package units) on the Python tree of the pinned native wheel, with ARCADEDB_NATIVE_LIB = the arm's image
# ($IMG/<ARM>/libarcadedb.so), ARCADEDB_NATIVE_ISOLATE_ARGS = -Xmx 50% of RAM (env.sh NATIVE_XMX_MIB, the same for every arm) and, for vec, ARCADEDB_VECTOR_PROVIDER = env.sh arm_prov (native = Highway; Q = panama), pinned to $CPUS (default 6,7).
# stdout = RESULT/CHECK/INFO lines (the program CHECKs that the mapped libarcadedb.so IS the arm's file: INFO lib ... lib_ok, lib_sha256). Never times by itself: run_ab_x.sh (shared timed lock, night_arm_gate) is the only caller on cores 6,7 and exports OPT_FROM_RUN_AB=1;
# without it cores 6,7 are refused (exit 4). Also the runner of train.sh (ARM I, cores 14,15, env SCALE / VEC_SEED / WB_SEED / OPT_TEARDOWN). Env: CPUS, SCALE (dry runs and training: divides sizes), RUN_TIMEOUT_S (hang guard only, default 14400), EXTRA_NATIVE (dry runs only: another isolate cap, refused on 6,7).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; LINE=$1; ARM=$2; UNIT=$3; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${OPT_FROM_RUN_AB:-}" ] && { echo "run_one_x.sh: cores 6,7 only through run_ab_x.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_NATIVE:-}" ] && { echo "run_one_x.sh: EXTRA_NATIVE is for dry runs only: refusing" >&2; exit 4; }
case $LINE in vec) PRG=$H/vec.py; PV=(ARCADEDB_VECTOR_PROVIDER="$(arm_prov "$ARM")");; wb) PRG=$H/wb.py; PV=();; *) echo "run_one_x.sh: LINE must be vec or wb" >&2; exit 2;; esac
case "$ARM" in [ACROPGQZI]) ;; *) echo "run_one_x.sh: bad arm $ARM" >&2; exit 2;; esac
LIB=$(arm_img "$ARM")/libarcadedb.so; [ -s "$LIB" ] || { echo "run_one_x.sh: no image $LIB" >&2; exit 1; }
mkdir -p "$WORK/$UNIT.$ARM"
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_LIBDIR -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_VECTOR_PROVIDER -u PYTHONPATH \
  ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$LIB" ARCADEDB_NATIVE_ISOLATE_ARGS="${EXTRA_NATIVE:--Xmx${NATIVE_XMX_MIB}m}" ${PV[@]+"${PV[@]}"} \
  PYTHONPATH="$TREE" BENCH_WORK="$WORK/$UNIT.$ARM" SIFT_DIR=~/bench-data/dense1m SCALE="${SCALE:-1}" \
  taskset -c "$CPUS" nice -n 0 timeout "${RUN_TIMEOUT_S:-14400}" uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PRG" "$UNIT" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

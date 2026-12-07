#!/usr/bin/env bash
# REMOVE WHEN: the vectorapi-native-ab-laptop study is finished. run_one.sh ARM UNIT: ONE fresh process of vec.py (UNIT one of $UNITS_ALL in env.sh) on the Python tree of the pinned native wheel, with ARCADEDB_NATIVE_LIB = the arm's image ($IMG/<ARM>/libarcadedb.so)
# and ARCADEDB_VECTOR_PROVIDER = the arm's provider (env.sh arm_prov: A D Z native = Highway, B C panama = the Java Vector API), pinned to $CPUS (default 6,7). stdout = RESULT/CHECK/INFO lines. vec.py CHECKs that the mapped libarcadedb.so IS the arm's file
# (INFO lib ... lib_ok, lib_sha256) and that jvector selected the arm's provider class. Never times by itself: run_ab.sh (timed lock, night_arm_gate) is the only caller on cores 6,7 and exports CS_FROM_RUN_AB=1; without it cores 6,7 are refused (exit 4).
# Env: CPUS, SCALE (dry runs: divides N and the query counts), EXTRA_NATIVE (dry runs only: an explicit isolate heap cap under quiet_build's memory scope; refused on 6,7).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; ARM=$1; UNIT=$2; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${EXTRA_NATIVE:-}" ] && { echo "run_one.sh: EXTRA_NATIVE is for dry runs only (the timed cores run the heap of env.sh): refusing" >&2; exit 4; }
case " $ARMS_ALL " in *" $ARM "*) ;; *) echo "run_one.sh: arm must be one of $ARMS_ALL" >&2; exit 2;; esac
LIB=$(arm_lib "$ARM"); [ -s "$LIB" ] || { echo "run_one.sh: no image $LIB (prep.sh)" >&2; exit 1; }
mkdir -p "$WORK/$UNIT.$ARM"
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_LIBDIR -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u ARCADEDB_VECTOR_PROVIDER -u PYTHONPATH \
  ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$LIB" ARCADEDB_NATIVE_ISOLATE_ARGS="${EXTRA_NATIVE:--Xmx${NATIVE_XMX_MIB}m}" ARCADEDB_VECTOR_PROVIDER="$(arm_prov "$ARM")" \
  PYTHONPATH="$TREE" BENCH_WORK="$WORK/$UNIT.$ARM" SIFT_DIR="$SIFT_DIR" SCALE="${SCALE:-1}" \
  taskset -c "$CPUS" nice -n 0 uv run --no-project --offline --python "$PYV" --with "numpy==$NP" python "$PROG" "$UNIT" "$ARM" 2>&1 < /dev/null \
  | grep -a -E "^(RESULT|CHECK|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"

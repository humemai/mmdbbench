#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# run_one.sh UNIT ARM: ONE fresh process of bisect_ab.py (UNIT n_crud, n_crud1k or n_crudcell; ARM A, B, C, D or Z = the native wheel of that arm, Z = the wheel of A again) on a fresh work folder, pinned to $CPUS (default 6,7, the timed pair).
# stdout = the RESULT/INFO/MEM/PARITY/ERR/CHECK lines of bisect_ab.py, stderr = the interpreter's and uv's own messages (the caller keeps both files; nothing is filtered away).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
# Env: CPUS, NUB_SCALE (full | smoke), NUB_TIMEOUT (default 1800 s, the hang guard; the process group is killed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
UNIT=${1:?unit}; ARM=${2:?arm}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $UNIT in n_crud|n_crud1k|n_crudcell) ;; *) echo "run_one.sh: unit must be n_crud, n_crud1k or n_crudcell: $UNIT" >&2; exit 2;; esac
case $ARM in A|Z) TREE=$BASE/x/A;; B|C|D) TREE=$BASE/x/$ARM;; *) echo "run_one.sh: ARM must be A, B, C, D or Z" >&2; exit 2;; esac
[ -d "$TREE" ] || { echo "run_one.sh: no wheel tree $TREE (run prep.sh first)" >&2; exit 4; }
ISO=$ISOLATE_ARGS; [ "$UNIT" = n_crudcell ] && ISO=$ISOLATE_ARGS_CELL   # the cell unit runs at the cell's tpch1 heap (env.sh)
W=$WORK/$UNIT.$ARM; rm -rf "$W"; mkdir -p "$W"
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_NATIVE_ISOLATE_ARGS="$ISO" \
  NUB_TREE="$TREE" NUB_DB="$W/db" NUB_SCALE="${NUB_SCALE:-full}" NUB_ARM="$ARM" \
  taskset -c "$CPUS" nice -n 0 timeout -k 20 "${NUB_TIMEOUT:-1800}" \
  uv run --no-project --offline --python "$PYV" --with "numpy==$NP" \
  python -I "$PROG" "$UNIT" < /dev/null
rc=$?
rm -rf "$W"
exit $rc

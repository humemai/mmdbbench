#!/usr/bin/env bash
# REMOVE WHEN: the native-update-bisect study (README.md here) is finished.
# run_one_spread.sh UNIT ARM (README amendment 6): as run_one.sh for the arm set of the variant "spread": ONE fresh process of bisect_ab.py (unit n_crudcell; ARM A, Z, P, B, E, F, G or H; Z = the wheel of A again) on a fresh work folder, pinned to $CPUS (default 6,7).
# stdout = the RESULT/INFO/MEM/PARITY/ERR/CHECK lines, stderr = the interpreter's and uv's own messages (the caller keeps both files). Never times by itself: run_spread.sh is the only caller and exports CS_FROM_RUN_AB=1; on the timed pairs 6,7 and 4,6 it refuses without it.
# Env: CPUS, NUB_SCALE (full | smoke), NUB_TIMEOUT (default 1800 s). NUB_SPREAD_FAKE (dry runs only, dry_spread.sh): the fake worker of that directory, no numpy, no pinning (a fake worker needs no core), nice 19.
set -u
H=$(cd "$(dirname "$0")" && pwd); export NUB_ENV_VARIANT=env-spread.sh; . "$H/env.sh" || exit 1
UNIT=${1:?unit}; ARM=${2:?arm}; CPUS=${CPUS:-6,7}
{ [ "$CPUS" = 6,7 ] || [ "$CPUS" = 4,6 ]; } && [ -z "${CS_FROM_RUN_AB:-}" ] && [ -z "${NIGHT_DRY:-}" ] && { echo "run_one_spread.sh: the timed threads $CPUS only through run_spread.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$UNIT" = n_crudcell ] || { echo "run_one_spread.sh: the variant spread runs the unit n_crudcell only: $UNIT" >&2; exit 2; }
case $ARM in A|Z) TREE=$BASE/x/A;; P|B|E|F|G|H) TREE=$BASE/x/$ARM;; *) echo "run_one_spread.sh: ARM must be A, Z, P, B, E, F, G or H" >&2; exit 2;; esac
[ -d "$TREE" ] || { echo "run_one_spread.sh: no wheel tree $TREE (run prep_spread.sh first)" >&2; exit 4; }
ISO=$ISOLATE_ARGS_CELL   # the cell unit runs at the cell's tpch1 heap (env.sh)
W=$WORK/$UNIT.$ARM; rm -rf "$W"; mkdir -p "$W"
if [ -n "${NUB_SPREAD_FAKE:-}" ]; then PIN=(nice -n 19); NP_ARGS=(); else PIN=(taskset -c "$CPUS" nice -n 0); NP_ARGS=(--with "numpy==$NP"); fi
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_NATIVE_ISOLATE_ARGS="$ISO" \
  NUB_TREE="$TREE" NUB_DB="$W/db" NUB_SCALE="${NUB_SCALE:-full}" NUB_ARM="$ARM" \
  "${PIN[@]}" timeout -k 20 "${NUB_TIMEOUT:-1800}" \
  uv run --no-project --offline --python "$PYV" ${NP_ARGS[@]+"${NP_ARGS[@]}"} \
  python -I "$PROG" "$UNIT" < /dev/null
rc=$?
rm -rf "$W"
exit $rc

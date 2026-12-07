#!/usr/bin/env bash
# REMOVE WHEN: the post3-glue-ab-laptop study (README.md here) is finished.
# run_one.sh UNIT ARM: ONE fresh process of post3_ab.py (UNIT j_rd_plain j_rd_tagged j_ins_ts j_ctl n_tx n_upd n_vec n_ctl; ARM A or Z = the released post2 wheel, B = the candidate wheel) on a fresh work folder, pinned to $CPUS (default 6,7, the timed pair).
# stdout = the RESULT/INFO/MEM/PARITY/ERR/CHECK lines of post3_ab.py, stderr = the interpreter's and uv's own messages (the caller keeps both files; nothing is filtered away).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
# Env: CPUS, GLUE_SCALE (full | smoke), GLUE_B_IS_A=1 (untimed dry run only: the B arm runs the released tree), GLUE_TIMEOUT (default 1800 s, the hang guard; the process group is killed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
UNIT=${1:?unit}; ARM=${2:?arm}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
[ "$CPUS" = 6,7 ] && [ -n "${GLUE_B_IS_A:-}" ] && { echo "run_one.sh: GLUE_B_IS_A is for untimed dry runs only: refusing on the timed cores" >&2; exit 4; }
case $UNIT in
  n_*) BE=native; ISO=$ISOLATE_ARGS; DEPS=();;
  j_*) BE=jvm; ISO=; DEPS=(--with "JPype1==$JP");;
  *) echo "run_one.sh: unit must start with n_ or j_: $UNIT" >&2; exit 2;;
esac
case $ARM in
  A|Z) TREE=$BASE/x/A-$BE;;
  B) if [ -n "${GLUE_B_IS_A:-}" ]; then TREE=$BASE/x/A-$BE; else TREE=$BASE/x/B-$BE; fi;;
  *) echo "run_one.sh: ARM must be A, B or Z" >&2; exit 2;;
esac
[ -d "$TREE" ] || { echo "run_one.sh: no wheel tree $TREE (run prep.sh first)" >&2; exit 4; }
W=$WORK/$UNIT.$ARM; rm -rf "$W"; mkdir -p "$W"
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_JVM_ARGS -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_NATIVE_ISOLATE_ARGS="$ISO" \
  GLUE_TREE="$TREE" GLUE_DB="$W/db" GLUE_SCALE="${GLUE_SCALE:-full}" GLUE_ARM="$ARM" \
  taskset -c "$CPUS" nice -n 0 timeout -k 20 "${GLUE_TIMEOUT:-1800}" \
  uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "pyarrow==$PA" --with "pandas==$PD" ${DEPS[@]+"${DEPS[@]}"} \
  python -I "$PROG" "$UNIT" < /dev/null
rc=$?
rm -rf "$W"
exit $rc

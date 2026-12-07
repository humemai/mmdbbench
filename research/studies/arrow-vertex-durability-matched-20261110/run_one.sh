#!/usr/bin/env bash
# REMOVE WHEN: the arrow-vertex-durability-matched study (README.md here) is finished.
# run_one.sh UNIT ARM: ONE fresh process of glue_dur.py (UNIT j_dur_asis | j_dur_on | j_dur_off; ARM A or Z = the released wheel, B = the candidate wheel) on a fresh work folder, pinned to $CPUS (default 6,7, the timed pair).
# The WAL regime of the unit is forced on BOTH arms the same way: asis = nothing forced; on = ARCADEDB_JVM_ARGS=-Darcadedb.txWAL=true (the engine's database setting, the route of the durability-wal study) and, inside the process,
# graph_batch(use_wal=True) added to the released route's own call (glue_dur.py); off = -Darcadedb.txWAL=false and use_wal=False. The candidate route has no graph_batch call: the database setting is all it has.
# stdout = the RESULT/INFO/MEM/WAL/WALSTAT/ERR/CHECK lines of glue_dur.py, stderr = the interpreter's and uv's own messages (the caller keeps both files; nothing is filtered away).
# Never times by itself: run_ab.sh (sources night_lib.sh: night_take lock, night_arm_gate) is the only caller and exports CS_FROM_RUN_AB=1; on the timed cores 6,7 this script refuses to start without it (exit 4).
# Env: CPUS, GLUE_SCALE (full | smoke), GLUE_TIMEOUT (default 1800 s, the hang guard; the process group is killed).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
UNIT=${1:?unit}; ARM=${2:?arm}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_one.sh: cores 6,7 only through run_ab.sh (shared timed lock): refusing" >&2; exit 4; }
case $UNIT in
  j_dur_asis) JA="";;
  j_dur_on) JA="-Darcadedb.txWAL=true";;
  j_dur_off) JA="-Darcadedb.txWAL=false";;
  *) echo "run_one.sh: unit must be j_dur_asis, j_dur_on or j_dur_off: $UNIT" >&2; exit 2;;
esac
case $ARM in
  A|Z) TREE=$BASE/x/A-jvm;;
  B) TREE=$BASE/x/B-jvm;;
  *) echo "run_one.sh: ARM must be A, B or Z" >&2; exit 2;;
esac
[ -d "$TREE" ] || { echo "run_one.sh: no wheel tree $TREE (run prep.sh first)" >&2; exit 4; }
W=$WORK/$UNIT.$ARM; rm -rf "$W"; mkdir -p "$W"
env -u ARCADEDB_NATIVE_LIB -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 ARCADEDB_JVM_ARGS="$JA" \
  GLUE_TREE="$TREE" GLUE_DB="$W/db" GLUE_SCALE="${GLUE_SCALE:-full}" GLUE_ARM="$ARM" \
  taskset -c "$CPUS" nice -n 0 timeout -k 20 "${GLUE_TIMEOUT:-1800}" \
  uv run --no-project --offline --python "$PYV" --with "numpy==$NP" --with "pyarrow==$PA" --with "pandas==$PD" --with "JPype1==$JP" \
  python -I "$PROG" "$UNIT" < /dev/null
rc=$?
rm -rf "$W"
exit $rc

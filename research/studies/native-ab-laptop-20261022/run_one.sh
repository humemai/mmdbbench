#!/usr/bin/env bash
# REMOVE WHEN: the native-ab-laptop study is finished. run_one.sh ARM (A = JVM wheel 26.10.2 over JPype, B = native preview wheel): four fresh processes (cold, oltp, sql, graph) one after the other; stdout = their
# RESULT/CHK/INFO/CHECK lines. Env: CPUS (default 6,7), GATE (1: night_gate before every process; 0 = none, dry runs), RAW (dir: full logs per process). Exit 3 when night_gate gave up (deadline + 30 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}
for WL in cold oltp sql graph; do
  [ "$GATE" = 1 ] && { night_gate || exit 3; }
  out=/dev/null; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$ARM.$WL.log"; }
  cd "$H"
  if [ "$ARM" = A ]; then
    env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH taskset -c $CPUS nice -n 0 \
      uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$WHEEL_JVM" python probe.py $WL 2>&1
  else
    env -u ARCADEDB_NATIVE_LIB ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$ALIAS" taskset -c $CPUS nice -n 0 \
      uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "$WHEEL_NATIVE" python probe.py $WL 2>&1
  fi | tee "$out" | grep -a -E "^(RESULT|CHECK ok|INFO |CHK )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
done

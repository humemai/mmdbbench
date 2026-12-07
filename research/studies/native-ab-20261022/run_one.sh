#!/usr/bin/env bash
# REMOVE WHEN: the native-ab study is finished. run_one.sh ARM (A = JPype 26.10.2 wheel, B = native image): four fresh processes (cold, oltp, sql, graph) one after the other; stdout = their
# RESULT/CHK/INFO/CHECK lines. Env: CPUS (default 6,7), GATE (1: quiet gate + 65 C gate before every process; 0 = none, dry runs), RAW (dir: full logs per process).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; ARM=$1; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}; TOOLS=$H/../../tools
temp() { echo $(( $(cat /sys/class/thermal/thermal_zone7/temp) / 1000 )); }
for WL in cold oltp sql graph; do
  if [ "$GATE" = 1 ]; then
    python3 -I "$TOOLS/quiet_gate.py" 30 900 || echo "$(date +%T) quiet gate timed out" >&2
    g0=$SECONDS; while [ "$(temp)" -gt 65 ] && [ $((SECONDS - g0)) -lt 300 ]; do sleep 5; done
  fi
  out=/dev/null; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$ARM.$WL.log"; }
  cd "$H"
  if [ "$ARM" = A ]; then
    env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_LIB -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH taskset -c $CPUS nice -n 0 \
      uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" --with "$WHEEL_JPYPE" python probe.py $WL 2>&1
  else
    env ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$PIN/lib/libarcadedb.so" ARCADEDB_NATIVE_ISOLATE_ARGS="$ISOLATE_ARGS" PYTHONPATH="$PIN/glue" taskset -c $CPUS nice -n 0 \
      uv run --no-project --offline --python $PYV --with "numpy==$NP" --with "JPype1==$JP" python probe.py $WL 2>&1
  fi | tee "$out" | grep -a -E "^(RESULT|CHECK ok|INFO |CHK )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
done

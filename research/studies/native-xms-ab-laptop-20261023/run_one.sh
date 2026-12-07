#!/usr/bin/env bash
# REMOVE WHEN: the native-xms-ab-laptop study (README in this folder) is finished.
# run_one.sh ARM WORKLOAD [side]: ONE fresh process running WORKLOAD (cold | oltp | sql | graph = probe.py, large = large.py). Stdout = RESULT/CHECK/INFO/CHK lines.
#   Stage B: ARM = A | B | C (isolate args from env.sh: A default, B/C the candidates), native dev1 wheel.
#   Stage A: ISOLATE_OVERRIDE="<args>" (also "" = default) replaces them; BACKEND=jvm runs the JVM wheel instead (JVM_PKG over JPype, args in ARCADEDB_JVM_ARGS); SIDE_FLAGS = the GC logging flags.
# side: an UNTIMED run with GC logging (SIDE_FLAGS, default -XX:+PrintGC); the full log goes to $SIDE_LOG (default $WORK0/side-logs/<wl>.<arm>.log) and `GCSUM {...}` (gcsum.py) is printed. No gate.
# Env: CPUS (default 6,7), GATE (1: night_gate before a timed process; 0 = none), RAW (dir: full log of a timed run). Exit 3 when night_gate gave up (deadline + 30 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; ARM=$1; WL=$2; SIDE=${3:-}; CPUS=${CPUS:-6,7}; GATE=${GATE:-1}; BACKEND=${BACKEND:-native}
SCRIPT=probe.py; [ "$WL" = large ] && SCRIPT=large.py
ARGS=$(isolate_args "$ARM"); [ -n "${ISOLATE_OVERRIDE+x}" ] && ARGS=$ISOLATE_OVERRIDE; out=/dev/null
if [ -n "$SIDE" ]; then ARGS="$ARGS ${SIDE_FLAGS:--XX:+PrintGC}"; mkdir -p "$WORK0/side-logs"; out=${SIDE_LOG:-$WORK0/side-logs/$WL.$ARM.log}
else [ "$GATE" = 1 ] && { night_gate || exit 3; }; [ -n "${RAW:-}" ] && { mkdir -p "$RAW"; out="$RAW/$WL.$ARM.log"; }; fi
cd "$H" || exit 1; mkdir -p "$BENCH_WORK"; s=$(date +%s.%N)
if [ "$BACKEND" = native ]; then
  env -u ARCADEDB_NATIVE_LIB -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_ISOLATE_ARGS="$ARGS" PYTHONPATH="$ALIAS:$NAT" taskset -c "$CPUS" nice -n 0 "$PY" $SCRIPT $WL 2>&1 \
    | tee "$out" | grep -a -E "^(RESULT|CHECK ok|INFO |CHK )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
else
  env -u ARCADEDB_BACKEND -u ARCADEDB_NATIVE_ISOLATE_ARGS -u PYTHONPATH -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS ARCADEDB_BACKEND=jpype ARCADEDB_JVM_ARGS="$ARGS" UV_OFFLINE=1 taskset -c "$CPUS" nice -n 0 \
    uv run --no-project --python 3.12 --with numpy==2.5.0 --with JPype1==1.7.1 --with "$JVM_PKG" python $SCRIPT $WL 2>&1 \
    | tee "$out" | grep -a -E "^(RESULT|CHECK ok|INFO |CHK )|^Traceback|^[A-Za-z.]*(Error|Exception)|AssertionError"
fi
if [ -n "$SIDE" ]; then e=$(date +%s.%N); echo "GCSUM $(python3 -I "$H/gcsum.py" "$out" "$(python3 -c "print(round($e-$s,2))")")"; fi

#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab-laptop study is finished. run_one.sh ARM: A = no cache, B1 = broad-trained cache, B2 = tiny-trained cache (all -XX:AOTMode=on for the cache arms so an unusable cache fails the run). CPUS default 6,7.
# GATE=1 (default): night_gate first (exit 3 when it gave up at DEADLINE + 30 min); GATE=0: none (dry runs).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"; CPUS=${CPUS:-6,7}
[ "${GATE:-1}" = 1 ] && { night_gate || exit 3; }
case $1 in A) ARGS="";; B1) ARGS="-XX:AOTCache=$CACHE_DIR/broad.aot -XX:AOTMode=on";; B2) ARGS="-XX:AOTCache=$CACHE_DIR/tiny.aot -XX:AOTMode=on";; esac
ARCADEDB_JVM_ARGS="$ARGS" taskset -c $CPUS nice -n 0 "$H/py.sh" probe.py 2>&1 | grep -a -E "^(RESULT|CHECK ok|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)"

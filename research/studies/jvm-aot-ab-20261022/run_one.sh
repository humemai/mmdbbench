#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab study is finished. run_one.sh ARM: A = no cache, B1 = broad-trained cache, B2 = tiny-trained cache (all -XX:AOTMode=on for the cache arms so an unusable cache fails the run). CPUS default 6,7.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; CPUS=${CPUS:-6,7}
case $1 in A) ARGS="";; B1) ARGS="-XX:AOTCache=$CACHE_DIR/broad.aot -XX:AOTMode=on";; B2) ARGS="-XX:AOTCache=$CACHE_DIR/tiny.aot -XX:AOTMode=on";; esac
ARCADEDB_JVM_ARGS="$ARGS" taskset -c $CPUS nice -n 0 "$H/py.sh" probe.py 2>&1 | grep -a -E "^(RESULT|CHECK ok|INFO )|^Traceback|^[A-Za-z.]*(Error|Exception)"

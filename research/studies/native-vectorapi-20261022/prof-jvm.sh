#!/usr/bin/env bash
# JVM half of prof.sh, rerun with VC_TOLIST=1 (the JPype bulk path needs a list of lists).
H=$(cd "$(dirname "$0")" && pwd); cd $H
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/vecprof; mkdir -p $W
export PYTHONPATH=$HOME/build-scratch/wt-native-perf8/bindings/python/src VC_N=50000 VC_PTRACE=1 VC_LOAD=bulk VC_TOLIST=1
ASP=$HOME/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64/bin/asprof
rm -f jvm.pid jvm.done; export VC_PIDFILE=$H/jvm.pid ARCADEDB_BACKEND=jpype; unset ARCADEDB_NATIVE_LIB
( while [ ! -s jvm.pid ]; do sleep 0.5; done; sleep 6; $ASP -e itimer -i 5ms -d 40 -o collapsed -f $H/jvm.collapsed $(cat jvm.pid) > jvm-asprof.log 2>&1 ) &
taskset -c 12,13 nice -n 10 $PY ../native-spike-20261021/vc7.py $W > jvm-run.log 2>&1
wait; echo done > jvm.done

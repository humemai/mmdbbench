#!/usr/bin/env bash
# Untimed profile of the 50k-vector LSM_VECTOR build: native image c (phase 8, CE 25.4.4.1.1 -O2 -H:-VectorAPISupport, Highway FFM) by gdb sampling, JVM (JPype) by async-profiler itimer. Direction only.
H=$(cd "$(dirname "$0")" && pwd); cd $H
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/vecprof; mkdir -p $W
export PYTHONPATH=$HOME/build-scratch/wt-native-perf8/bindings/python/src VC_N=50000 VC_PTRACE=1 VC_LOAD=bulk
ASP=$HOME/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64/bin/asprof
# native
rm -f native.pid; export VC_PIDFILE=$H/native.pid ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/p8perf/c/libarcadedb.so
bash ../native-spike-20261021/gdbprof7.sh $H/native.pid $H/native-gdb.txt 45 6 &
taskset -c 12,13 nice -n 10 $PY ../native-spike-20261021/vc7.py $W > native-run.log 2>&1
wait
# jvm
rm -f jvm.pid; export VC_PIDFILE=$H/jvm.pid ARCADEDB_BACKEND=jpype; unset ARCADEDB_NATIVE_LIB
( while [ ! -s jvm.pid ]; do sleep 0.5; done; sleep 4; $ASP -e itimer -i 5ms -d 40 -o collapsed -f $H/jvm.collapsed $(cat jvm.pid) > jvm-asprof.log 2>&1 ) &
taskset -c 12,13 nice -n 10 $PY ../native-spike-20261021/vc7.py $W > jvm-run.log 2>&1
wait
echo done > prof.done

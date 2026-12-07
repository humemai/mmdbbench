#!/usr/bin/env bash
# gdb profile of phase 7 image img1 (symbols kept) with the Highway FFM provider active (libjvector.so found via java.library.path). Direction only.
H=$(cd "$(dirname "$0")" && pwd); cd $H
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/vecprof; mkdir -p $W
export PYTHONPATH=$HOME/build-scratch/wt-native-perf8/bindings/python/src VC_N=50000 VC_PTRACE=1 VC_LOAD=bulk
rm -f hw.pid hw.done; export VC_PIDFILE=$H/hw.pid ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/p7perf/img1/libarcadedb.so
export ARCADEDB_NATIVE_ISOLATE_ARGS="-Djvector.vectorization_provider=native -Djava.library.path=$HOME/build-scratch/native-lib/vecprof-hw"
bash ../native-spike-20261021/gdbprof7.sh $H/hw.pid $H/hw-gdb.txt 45 6 &
taskset -c 12,13 nice -n 10 $PY ../native-spike-20261021/vc7.py $W > hw-run.log 2>&1
wait; echo done > hw.done

#!/usr/bin/env bash
# Untimed gdb-sample profile of the 50k x 128-d LSM_VECTOR build (vc7.py) on the hw-a / hw-b images (build-hw-chain.sh). Direction only, never a timing.
# usage: prof-hw2.sh RUNTAG IMAGETAG PROVIDER   e.g. a-default a default | a-native a native | b-native b native  (IMGDIR=dir overrides the image directory)
# Heavy run: invoke through tools/quiet_build.sh (NEED_GB=4). The provider is forced with -Djvector.vectorization_provider (upstream's configureJVectorProvider forces scalar otherwise).
# Provider proof: hw2-RUNTAG-provider.txt must say NativeVectorizationProvider (native) / DefaultVectorizationProvider (default), or the run is void. Writes hw2-RUNTAG.done.
H=$(cd "$(dirname "$0")" && pwd); cd $H; run=$1 img=$2 prov=$3; L=${IMGDIR:-$HOME/build-scratch/native-lib/hw-$img}
while [ ! -f $L/build.done ]; do sleep 20; done
if [ ! -f $L/libarcadedb.so ]; then echo "image hw-$img missing: $(cat $L/build.done)" > hw2-$run.done; exit 1; fi
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/vecprof; mkdir -p $W
export PYTHONPATH=$HOME/build-scratch/wt-native-preview/bindings/python/src VC_N=50000 VC_PTRACE=1 VC_LOAD=bulk ARCADEDB_BACKEND=native VC_PIDFILE=$H/hw2-$run.pid ARCADEDB_NATIVE_LIB=$L/libarcadedb.so
export ARCADEDB_NATIVE_ISOLATE_ARGS="-Djvector.vectorization_provider=$prov"
rm -f hw2-$run.pid hw2-$run.done
bash ../native-spike-20261021/gdbprof7.sh $H/hw2-$run.pid $H/hw2-$run-gdb.txt 45 6 &
taskset -c 12,13 nice -n 10 $PY ../native-spike-20261021/vc7.py $W > hw2-$run-run.log 2>&1
wait; grep -a -E "VectorizationProvider|species|Highway|^LOAD_S|DIST0" hw2-$run-run.log > hw2-$run-provider.txt
echo "done $(date +%H:%M) $(grep -a -c . hw2-$run-gdb.txt) gdb lines" > hw2-$run.done

#!/usr/bin/env bash
# phase 8, one build per quiet_build job (NEED_GB=13 JOB_MEM_GB=14, started by chain8.sh): chain8-build.sh TAG [native-image options]. Builds image TAG, records its sha256 next to img1's, runs smoke8.py on it.
H=$(cd "$(dirname "$0")" && pwd); cd $H
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/nv; mkdir -p $W
WT=$HOME/build-scratch/wt-native-perf8; P=$HOME/build-scratch/native-lib/p8perf
export PYTHONPATH=$WT/bindings/python/src NO_QB=1
t=$1; shift
bash $WT/native-spike/scripts/phase8-build.sh $t "$@" > build-$t.out 2>&1
[ -f $P/$t/libarcadedb.so ] || { echo "build $t failed"; exit 1; }
sha256sum $P/$t/libarcadedb.so $HOME/build-scratch/native-lib/p7perf/img1/libarcadedb.so > sha-$t.txt
taskset -c 12,13 env ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$P/$t/libarcadedb.so $PY smoke8.py $W > smoke-$t.out 2>&1
exit 0

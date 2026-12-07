#!/usr/bin/env bash
# phase 8 step 2 (one quiet_build job, NEED_GB=4): probe splits, the ladder (run8.sh), parity on images a and b and the baseline (img1 + phase 7 glue).
H=$(cd "$(dirname "$0")" && pwd); cd $H
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/nv
WT=$HOME/build-scratch/wt-native-perf8; P=$HOME/build-scratch/native-lib/p8perf; IMG1=$HOME/build-scratch/native-lib/p7perf/img1/libarcadedb.so
export PYTHONPATH=$WT/bindings/python/src
split() { taskset -c 12,13 env ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$2 $PY probe8.py $W 100000 > split-$1.out 2>&1; }
[ -f $P/a/libarcadedb.so ] && split a $P/a/libarcadedb.so
split p7 $IMG1
taskset -c 12,13 env ARCADEDB_BACKEND=jpype $PY probe8.py $W 100000 > split-jpype.out 2>&1
bash run8.sh > run8.out 2>&1
for t in a b; do
  [ -f $P/$t/libarcadedb.so ] && env ARCADEDB_NATIVE_LIB=$P/$t/libarcadedb.so $PY ../parity.py --repo $WT --python $PY --backend native --out parity-8$t.tsv --cores 12-15 > parity-8$t.run.log 2>&1
done
env ARCADEDB_NATIVE_LIB=$IMG1 $PY ../parity.py --repo $HOME/build-scratch/wt-native-perf --python $PY --backend native --out parity-p7base.tsv --cores 12-15 > parity-p7base.run.log 2>&1
exit 0

#!/usr/bin/env bash
cd "$(dirname "$0")"
L=$HOME/build-scratch/native-lib/p5/p6samp/libarcadedb.so
export PROF6_BIN=
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
export PYTHONPATH=$HOME/build-scratch/wt-native-spike/bindings/python/src ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=$L
W=$HOME/build-scratch/native-lib/p6/w
echo "### prof6 binary on";  taskset -c 12,13 nice -n 10 $PY prof6_load.py $W 20000 2>&1 | grep "us/op" > prof6-binary-on.out; cat prof6-binary-on.out
echo "### prof6 binary off"; ARCADEDB_NATIVE_BINARY=0 taskset -c 12,13 nice -n 10 $PY prof6_load.py $W 20000 2>&1 | grep "us/op" > prof6-binary-off.out; cat prof6-binary-off.out
./vc6.sh jpype-a jpype -
./vc6.sh image-bin-a native $L
./vc6.sh jpype-b jpype -
./vc6.sh image-bin-b native $L
./vc6.sh image-json native $L ARCADEDB_NATIVE_BINARY=0
./vc6.sh image-sample native $L ARCADEDB_NATIVE_SAMPLE=20
echo RUN6_DONE

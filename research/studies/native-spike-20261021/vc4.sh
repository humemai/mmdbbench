#!/usr/bin/env bash
# phase 4: Highway through GraalVM C function pointers; same vector_check.py as phases 2/3 (cores 12-13, nice 10)
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
W=$HOME/build-scratch/native-lib/vec4; mkdir -p $W
ARCADEDB_VECTOR_PROVIDER=native PYTHONPATH=$HOME/build-scratch/wt-native-spike/bindings/python/src ARCADEDB_BACKEND=native \
  ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/dir6/libarcadedb.so taskset -c 12,13 nice -n 10 $PY vector_check.py $W > vector-native4-highway-cfp.log 2>&1
grep -a -E "^(BACKEND|LOAD_S)|Highway" vector-native4-highway-cfp.log | tail -4
echo ALLDONE

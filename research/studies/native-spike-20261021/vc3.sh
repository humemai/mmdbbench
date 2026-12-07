#!/usr/bin/env bash
# phase 3 vector checks: three images/providers, same vector_check.py as phase 2 (cores 12-13, nice 10)
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
W=$HOME/build-scratch/native-lib/vec3; mkdir -p $W
run() { # name dir provider
  echo "### $1 lib=$2 provider=$3"
  ARCADEDB_VECTOR_PROVIDER=$3 PYTHONPATH=$HOME/build-scratch/wt-native-spike/bindings/python/src ARCADEDB_BACKEND=native \
    ARCADEDB_NATIVE_LIB=$HOME/build-scratch/native-lib/$2/libarcadedb.so taskset -c 12,13 nice -n 10 $PY vector_check.py $W > vector-native3-$1.log 2>&1
  grep -a -E "^(BACKEND|LOAD_S)|Highway|Using |Preferred" vector-native3-$1.log | tail -5
}
run default-compat dir5 default
run panama-v3-vapi dirv3 panama
echo ALLDONE

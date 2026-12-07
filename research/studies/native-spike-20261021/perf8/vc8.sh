#!/usr/bin/env bash
# phase 8 vector build, untimed direction: vc8.sh NAME BACKEND LIB (cores 12-13). Same vc7.py as phase 7, phase 8 glue. Output perf8/vec-NAME.log.
H=$(cd "$(dirname "$0")" && pwd); cd $H
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python; W=$HOME/build-scratch/native-lib/vec8; mkdir -p $W
name=$1 backend=$2 lib=$3
export PYTHONPATH=$HOME/build-scratch/wt-native-perf8/bindings/python/src ARCADEDB_BACKEND=$backend
if [ "$lib" != "-" ]; then export ARCADEDB_NATIVE_LIB=$lib; else unset ARCADEDB_NATIVE_LIB; fi
[ -f "$lib" ] || [ "$lib" = "-" ] || { echo "no image $lib" > vec-$name.log; exit 0; }
taskset -c 12,13 nice -n 10 $PY ../vc7.py $W > vec-$name.log 2>&1

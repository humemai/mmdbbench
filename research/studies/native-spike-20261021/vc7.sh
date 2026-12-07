#!/usr/bin/env bash
# phase 7: usage vc7.sh NAME BACKEND LIB [ENV=VAL ...]. cores 12-13, nice 10, direction only. Output vector-p7-NAME.log here.
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
W=$HOME/build-scratch/native-lib/vec7; mkdir -p $W
name=$1 backend=$2 lib=$3; shift 3
cd "$(dirname "$0")"
export PYTHONPATH=$HOME/build-scratch/wt-native-perf/bindings/python/src ARCADEDB_BACKEND=$backend
[ "$lib" != "-" ] && export ARCADEDB_NATIVE_LIB=$lib
echo "### $name backend=$backend lib=$lib $*"
env "$@" taskset -c 12,13 nice -n 10 $PY vc7.py $W > vector-p7-$name.log 2>&1
grep -a -E "^(BACKEND|LOAD_S)|DIAG_TIMERS|Traceback|Error" vector-p7-$name.log | tail -4

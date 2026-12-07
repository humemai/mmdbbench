#!/usr/bin/env bash
# phase 6: usage vc6.sh NAME BACKEND LIB [ENV=VAL ...]. Same vector_check.py as phases 2-5 through vc6.py; cores 12-13, nice 10, direction only.
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
W=$HOME/build-scratch/native-lib/vec6; mkdir -p $W
name=$1 backend=$2 lib=$3; shift 3
cd "$(dirname "$0")"
export PYTHONPATH=$HOME/build-scratch/wt-native-spike/bindings/python/src ARCADEDB_BACKEND=$backend
[ "$lib" != "-" ] && export ARCADEDB_NATIVE_LIB=$lib
echo "### $name backend=$backend lib=$lib $*"
env "$@" taskset -c 12,13 nice -n 10 $PY vc6.py $W > vector-p6-$name.log 2>&1
grep -a -E "^(BACKEND|LOAD_S)|DIAG_TIMERS" vector-p6-$name.log | tail -3

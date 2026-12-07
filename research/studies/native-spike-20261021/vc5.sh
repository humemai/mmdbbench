#!/usr/bin/env bash
# phase 5 vector checks on GraalVM CE 25.4.4.1.1 images (+ same-session 25.0.2 phase 2 image and JPype). Same vector_check.py as phases 2-4,
# cores 12-13, nice 10, one run each, direction only. usage: vc5.sh NAME BACKEND LIB PROVIDER   (LIB "-" for jpype, PROVIDER "-" = unset)
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
W=$HOME/build-scratch/native-lib/vec5; mkdir -p $W
name=$1 backend=$2 lib=$3 prov=$4
cd "$(dirname "$0")"
export PYTHONPATH=$HOME/build-scratch/wt-native-spike/bindings/python/src ARCADEDB_BACKEND=$backend
[ "$lib" != "-" ] && export ARCADEDB_NATIVE_LIB=$lib
[ "$prov" != "-" ] && export ARCADEDB_VECTOR_PROVIDER=$prov
echo "### $name backend=$backend lib=$lib provider=$prov"
taskset -c 12,13 nice -n 10 $PY vector_check.py $W > vector-p5-$name.log 2>&1
grep -a -E "^(BACKEND|LOAD_S)|Highway|Using |Preferred" vector-p5-$name.log | tail -4

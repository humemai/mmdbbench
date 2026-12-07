#!/usr/bin/env bash
# untimed direction, NOT ab.py. cores 12-13, nice 0. usage: run.sh   (writes out/*.log)
H=$(cd "$(dirname "$0")" && pwd); cd $H; mkdir -p out
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
LIB=$HOME/build-scratch/native-lib/p5/p6bin/libarcadedb.so
W=$HOME/build-scratch/native-lib/nv; mkdir -p $W
export PYTHONPATH=$HOME/build-scratch/wt-native-spike/bindings/python/src
run() { # backend tag args...
  b=$1; shift; tag=$1; shift
  if [ $b = native ]; then export ARCADEDB_NATIVE_LIB=$LIB; else unset ARCADEDB_NATIVE_LIB; fi
  ARCADEDB_BACKEND=$b taskset -c 12,13 $PY "$@" > out/$tag.log 2>&1
  grep -a -E "NVRESULT|COLD|Traceback|Error" out/$tag.log | tail -3
}
# extra reps 3-4 for sql and graph (reps 1-2 of jpype were noisy: other agents loaded the laptop)
for rep in 3 4; do
  for wl in sql graph; do
    for b in jpype native; do echo "## $wl $b rep$rep"; run $b $wl-$b-$rep nv.py $wl $W; done
  done
done
echo NV_DONE

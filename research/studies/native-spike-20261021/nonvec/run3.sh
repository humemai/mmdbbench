#!/usr/bin/env bash
# untimed direction, NOT ab.py: phase 7 img2 (native-perf fa1845e9ad, scalar provider build-time initialized) + phase 7 glue vs JPype, the non-vector workloads, 2 reps alternating. cores 12-13.
H=$(cd "$(dirname "$0")" && pwd); cd $H; mkdir -p out
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
LIB=$HOME/build-scratch/native-lib/p7perf/img2/libarcadedb.so
W=$HOME/build-scratch/native-lib/nv; mkdir -p $W
export PYTHONPATH=$HOME/build-scratch/wt-native-perf/bindings/python/src
run() { # backend tag args...
  b=$1; shift; tag=$1; shift
  if [ $b = native ]; then export ARCADEDB_NATIVE_LIB=$LIB; else unset ARCADEDB_NATIVE_LIB; fi
  ARCADEDB_BACKEND=$b taskset -c 12,13 $PY "$@" > out/$tag.log 2>&1
  grep -a -E "NVRESULT|COLD|Traceback|Error" out/$tag.log | tail -3
}
for rep in p7a p7b; do
  for wl in oltp sql graph; do
    if [ $rep = p7a ]; then o="jpype native"; else o="native jpype"; fi
    for b in $o; do echo "## $wl $b $rep"; run $b $wl-$b-$rep nv.py $wl $W; done
  done
done
echo NV3_DONE

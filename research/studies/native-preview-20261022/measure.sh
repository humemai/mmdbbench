#!/usr/bin/env bash
# compatibility image vs x86-64-v3 image, untimed (NOT ab.py), same session, alternating C V V C C V (C = compatibility, V = v3), cores 12-13.
# Workloads: vc7.py row mode (100k x 128-d vectors: load / index build / 1,000 searches), nv.py oltp and sql. Outputs in measure-out/.
H=$(cd "$(dirname "$0")" && pwd); cd $H; mkdir -p measure-out
S=$H/../native-spike-20261021
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python
W=$HOME/build-scratch/native-lib/nv-preview; mkdir -p $W
C=$HOME/build-scratch/native-lib/preview; V=$HOME/build-scratch/native-lib/preview-v3
export PYTHONPATH=$HOME/build-scratch/wt-native-preview/bindings/python/src ARCADEDB_BACKEND=native ARCADEDB_NATIVE_SKIP_CPU_CHECK=1
i=0
for img in C V V C C V; do
  i=$((i+1)); d=$C; [ $img = V ] && d=$V
  export ARCADEDB_NATIVE_LIB=$d/libarcadedb.so
  taskset -c 12,13 nice -n 10 $PY $S/vc7.py $W > measure-out/vec-$img-$i.log 2>&1
  for wl in oltp sql; do taskset -c 12,13 nice -n 10 $PY $S/nonvec/nv.py $wl $W > measure-out/$wl-$img-$i.log 2>&1; done
  echo "run $i $img done $(date +%T)"
done
$PY $H/summarize.py > measure-summary.txt 2>&1
echo MEASURE_DONE > measure.done

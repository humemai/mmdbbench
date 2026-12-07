#!/usr/bin/env bash
# Bisect of the GavAsyncReopen "fresh build / dropped and rebuilt / restored from disk" slowdown: A = O (89100cb279) against builds between O and N (prebuilt CI jars). 48b6b2e5cf = merge of #9610 (#9572 light edges and GraphBatch reach views), 77588b8dc6 = merge of #8307, aad307770d = merge of #9684. Cores 6-7, JDK 25, 14 rounds. Run under taskset -c 10-11.
S=$(cd "$(dirname "$0")" && pwd); export GATE_C=65
for c in 77588b8dc6 48b6b2e5cf aad307770d; do
  RUN1=$S/wrap.sh NEWLIB=$HOME/build-scratch/jars-$c/arcadedb-lib XMX=3g MEM=4g TMO=900 "$S/ab_run.sh" run1 bis-gav-$c 25 14 "$S/../gav-lifecycle-20261010/GavAsyncReopen.java"
done
"$S/cleanup_sweep.sh"; echo BISECTGAV-DONE

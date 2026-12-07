#!/usr/bin/env bash
# REMOVE WHEN: the grouped-neighbors follow-up is filed or dropped
S=$(cd "$(dirname "$0")" && pwd); L=$HOME/build-scratch/jars-3f617f9018/arcadedb-lib
export CORES=8-9 NICE=19 XMX=1g MEM=2g TMO=900
for rep in 1 2; do for jdk in 25 21; do
  JVMFLAGS= "$S/run1.sh" "$S/src/GroupedNeighborsChurn.java" "$L" $jdk "$S/out/followup/hot.r$rep.main-$jdk" 40
  JVMFLAGS=-Dhotdel=0 "$S/run1.sh" "$S/src/GroupedNeighborsChurn.java" "$L" $jdk "$S/out/followup/uni.r$rep.main-$jdk" 40
done; done
echo FOLLOWUP-DONE > "$S/out/followup/done"

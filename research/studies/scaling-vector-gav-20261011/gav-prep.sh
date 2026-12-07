#!/usr/bin/env bash
# Builds the base graphs (no view) for 100k, 300k, 1M vertices, degree 10, in ~/build-scratch/scaling-20261011/base/N. Correctness-class work (not timed): cores 14-15, nice 19.
cd "$(dirname "$0")"
B=$HOME/build-scratch/scaling-20261011/base
for n in 100000 300000 1000000; do
  [ -d $B/$n/d ] && continue
  mkdir -p $B/$n
  DBDIR=$B/$n XMX=2500m MEM=3g TMO=3600 ./run1.sh 14-15 19 src/GavPrep.java 25 out/gavprep-$n @DB@ $n 10
done

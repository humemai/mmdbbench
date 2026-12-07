#!/usr/bin/env bash
# GAV scaling sweep: reps x {100k,300k,1M} x {SYNCHRONOUS, ASYNCHRONOUS, NONE (no view: mutation baseline)}; each run starts from a fresh copy of the base graph (gav-prep.sh). Timing cores 6-7, JDK 25, -Xmx2500m, container 3g.
# usage: gav-sweep.sh REPS [SIZES...] ; resumable (skips points with "# exit 0").
cd "$(dirname "$0")"
B=$HOME/build-scratch/scaling-20261011/base; W=$HOME/build-scratch/scaling-20261011/work
REPS=$1; shift; SIZES=${*:-100000 300000 1000000}
for rep in $(seq 1 $REPS); do for n in $SIZES; do for mode in SYNCHRONOUS ASYNCHRONOUS NONE; do
  o=out/gav-$mode-$n-rep$rep
  grep -q '^# exit 0' $o.txt 2>/dev/null && continue
  rm -rf $W; mkdir -p $W; cp -r $B/$n/d $W/d
  DBDIR=$W XMX=2500m MEM=3g TMO=5400 ./run1.sh 6-7 0 src/GavScale.java 25 $o @DB@ $n 10 $mode
  echo "$(date -Is) done $o rc=$?"
  rm -rf $W
done; done; done

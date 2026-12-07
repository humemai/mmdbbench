#!/usr/bin/env bash
# Diagnostic: the smallest -Xmx at which the FULL 2-hop count (100 million paths at 1M vertices) completes on a fresh view. FULLONLY mode, SYNCHRONOUS, one query, 300 s watchdog.
cd "$(dirname "$0")"
B=$HOME/build-scratch/scaling-20261011/base; W=$HOME/build-scratch/scaling-20261011/work
for pt in 100000:500m 100000:800m 100000:1200m 300000:800m 300000:1400m 300000:2000m 1000000:2800m; do
  n=${pt%%:*}; x=${pt##*:}; o=diag/gav-minheap-$n-$x
  grep -q '^# exit' $o.txt 2>/dev/null && continue
  rm -rf $W; mkdir -p $W; cp -r $B/$n/d $W/d
  DBDIR=$W XMX=$x MEM=3g TMO=900 ./run1.sh 6-7 0 src/GavScale.java 25 $o @DB@ $n 10 SYNCHRONOUS_FULLONLY
  echo "$(date -Is) done $o rc=$?"; grep -E "full_only" $o.txt | cut -c1-200
  rm -rf $W
done

#!/usr/bin/env bash
# Vector scaling sweep: 5 reps x {100k,300k,1M} x {COSINE,EUCLIDEAN}, interleaved by rep so drift hits all sizes alike. Timing cores 6-7, JDK 25, -Xmx2500m, container 3g.
# Resumable: a point whose out/vec-*.txt exists with "# exit 0" is skipped. run1.sh pauses while ~/build-scratch/.laptop-quiet exists and applies the memory gate.
cd "$(dirname "$0")"
for rep in 1 2 3 4 5; do for n in 100000 300000 1000000; do for sim in COSINE EUCLIDEAN; do
  o=out/vec-$sim-$n-rep$rep
  grep -q '^# exit 0' $o.txt 2>/dev/null && continue
  XMX=2500m MEM=3g TMO=5400 ./run1.sh 6-7 0 src/VecScale.java 25 $o @DB@ $sim $n 1000 @GT@/gt-$sim-$n.tsv
  echo "$(date -Is) done $o rc=$?"
done; done; done

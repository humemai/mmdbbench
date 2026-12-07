#!/usr/bin/env bash
# Brute-force oracles for the vector scaling runs (correctness-only: cores 14-15, nice 19).
cd "$(dirname "$0")"
for sim in COSINE EUCLIDEAN; do for n in 100000 300000 1000000; do
  [ -s gt/gt-$sim-$n.tsv ] || XMX=1500m MEM=3g TMO=1800 ./run1.sh 14-15 19 src/Oracle.java 25 out/oracle-$sim-$n $sim $n 1000 @GT@/gt-$sim-$n.tsv
done; done

#!/usr/bin/env bash
# runall.sh NAME : run repro/NAME.java on lib-b22b, lib-cecb, lib-2691 x JDK 25, 21; outputs to out/NAME-<lib>-<jdk>.txt (at most 3 containers at once)
cd "$(dirname "$0")"; N=$1; D=repro/$N.java
for L in b22b cecb 2691; do for J in 25 21; do
  while [ $(docker ps --filter name=huntdocs -q | wc -l) -ge 3 ]; do sleep 2; done
  ( LOG=/dev/null ./run.sh $D $L $J > out/$N-$L-$J.txt 2>&1 ) &
  sleep 0.5
done; done; wait

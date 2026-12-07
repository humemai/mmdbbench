#!/usr/bin/env bash
# ab.sh JDK N: N alternating pairs of CommitBreak JVMs, official 26.10.1 jars (d36b4ca3ae) then CI main jars (af4ce03048), P cores 0-3.
H=$(dirname "$(readlink -f "$0")"); JDK=$1; N=$2
O=~/build-scratch/repin-official-26101/lib-official; M=~/build-scratch/ci-37719490437
for i in $(seq 1 $N); do
  $H/run.sh $O $JDK ab-official-jdk$JDK-$i 9 4 1000 lane,api,ro,ins,upd 2>&1 | grep -E '^(RESULT|ENV|COND)' > /dev/null
  $H/run.sh $M $JDK ab-main-jdk$JDK-$i 9 4 1000 lane,api,ro,ins,upd 2>&1 | grep -E '^(RESULT|ENV|COND)' > /dev/null
done

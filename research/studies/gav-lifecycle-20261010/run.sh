#!/usr/bin/env bash
# run.sh: GavLifecycle on official 26.10.1 and the newest main jars, JDK 25 and 21, through the sweep's run1.sh (cores 6-7, container 4g).
set -u
S=$(cd "$(dirname "$0")" && pwd); R1=$S/../regression-sweep-fd407f1bc0-20261009/run1.sh
mkdir -p "$S/out"
for jdk in 25 21; do
  for arm in r26101:$HOME/build-scratch/lib-official-26.10.1 new:$HOME/build-scratch/jars-a7d931233d/arcadedb-lib; do
    XMX=3g MEM=4g TMO=1500 "$R1" "$S/GavLifecycle.java" "${arm#*:}" $jdk "$S/out/${arm%%:*}-jdk$jdk" 50000 8
  done
done
grep -H "RESULT\|SUMMARY\|Exception" "$S"/out/*.txt | sed "s|$S/out/||"

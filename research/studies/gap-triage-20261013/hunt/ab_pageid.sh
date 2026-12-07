#!/usr/bin/env bash
# REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
cd "$(dirname "$0")"
export DATA=$HOME/bench-data XMX=2g MEM=3g
CSV=/data/ldbc/sf1/social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter/dynamic
for jdk in 25 21; do
  python3 abrun.py h3f-pageid-jdk$jdk 12 $jdk 6-7 Q '^VALUE (\w+) ([0-9.]+)' - $HOME/build-scratch/gap-triage-20261013/patch-pageid -- $CSV 0 time h3f 2 > out/abrun-h3f-pageid-jdk$jdk.log 2>&1
  python3 ../../../tools/ab.py out/h3f-pageid-jdk$jdk.h3f.jsonl --noise $HOME/build-scratch/laptop_noise.jsonl > out/h3f-pageid-jdk$jdk.verdict.txt
done
echo ALLDONE > out/ab_pageid.done

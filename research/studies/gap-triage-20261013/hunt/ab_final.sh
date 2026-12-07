#!/usr/bin/env bash
# REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
cd "$(dirname "$0")"
export DATA=$HOME/bench-data XMX=2g MEM=3g
CSV=/data/ldbc/sf1/social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter/dynamic
for jdk in 25 21; do
  python3 abrun.py tri2-jdk$jdk 11 $jdk 6-7 Q '^VALUE (\w+) ([0-9.]+)' - $HOME/build-scratch/gap-triage-20261013/patch-gavfilter -- $CSV 1 time tri 2 > out/abrun-tri2-jdk$jdk.log 2>&1
  python3 ../../../tools/ab.py out/tri2-jdk$jdk.tri.jsonl --noise $HOME/build-scratch/laptop_noise.jsonl > out/tri2-jdk$jdk.verdict.txt
done
echo ALLDONE > out/ab_final.done

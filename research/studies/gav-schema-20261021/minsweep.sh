#!/usr/bin/env bash
# REMOVE WHEN: see MinSuper.java. Variants of MinSuper on one build/JDK: minsweep.sh <sha10> <jdk>
cd "$(dirname "$0")"
CPUS=12-13 ./minrun.sh $1 $2 v0 -Drep=30 &
CPUS=14-15 ./minrun.sh $1 $2 noedge -Drep=30 -Dedge=0 &
CPUS=12-13 ./minrun.sh $1 $2 ins2 -Drep=30 -Dinserts=2 &
CPUS=14-15 ./minrun.sh $1 $2 u0 -Drep=30 -Du=0 &
wait
for t in v0 noedge ins2 u0; do echo "$t: $(grep SUMMARY out/min-$1-$2-$t.txt)"; done

#!/usr/bin/env bash
# REMOVE WHEN: see VecRecall.java. Matrix of VecRecall runs on cores 2-5.
cd "$(dirname "$0")"
N=100000
for m in bulk incr incrwarm rebuild; do ./runv.sh 03635fd1fb $N 64 $m 16 64 1 1000; done
./runv.sh 74282bfd9e $N 64 bulk 16 64 1 1000
./runv.sh 74282bfd9e $N 64 incr 16 64 1 1000
for mb in "32 64" "32 100" "16 200" "32 200"; do set -- $mb; ./runv.sh 03635fd1fb $N 64 bulk $1 $2 1 1000; ./runv.sh 03635fd1fb $N 64 incr $1 $2 1 1000; done
echo ALLDONE > out/batch1.done

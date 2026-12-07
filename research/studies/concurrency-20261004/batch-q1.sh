#!/usr/bin/env bash
# Q1 batch: DelRetry, heap 2g (the 3g run hit the 4 GiB container cap: memory.peak = cap, container stall 93 ms)
cd "$(dirname "$0")"
export HEAP=2g
A="2500 1,2,3,4 noedge,random-hub,private-hub,bucket,separate immediate,engine3,engine100"
./run.sh src/DelRetry.java 98a1 25 delretry-98a1-jdk25-r1 $A 0
./run.sh src/DelRetry.java 98a1 21 delretry-98a1-jdk21-r1 $A 1
./run.sh src/DelRetry.java 98a1 25 delretry-98a1-jdk25-r2 $A 2
./run.sh src/DelRetry.java 98a1 21 delretry-98a1-jdk21-r2 $A 3

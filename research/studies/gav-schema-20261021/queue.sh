#!/usr/bin/env bash
# REMOVE WHEN: see GavSchema.java. Two lanes (cores 12-13 and 14-15), SYNCHRONOUS / ASYNCHRONOUS in parallel per (build, jdk).
cd "$(dirname "$0")"
for bj in "03635fd1fb 21" "e5040d0339 21" "03635fd1fb 25" "e5040d0339 25"; do
  set -- $bj
  CPUS=12-13 ./run.sh $1 $2 SYNCHRONOUS > out/log-$1-$2-SYNCHRONOUS.txt 2>&1 &
  CPUS=14-15 ./run.sh $1 $2 ASYNCHRONOUS > out/log-$1-$2-ASYNCHRONOUS.txt 2>&1 &
  wait
done
echo QUEUE DONE > out/queue-done.txt

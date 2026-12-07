#!/usr/bin/env bash
# REMOVE WHEN: see GavSchema.java. Two lanes: cores 12-13 run SYNCHRONOUS, cores 14-15 ASYNCHRONOUS (the first main/21 ASYNCHRONOUS run was started earlier by hand).
cd "$(dirname "$0")"
laneA() {
  for bj in "e5040d0339 21" "03635fd1fb 25" "e5040d0339 25"; do set -- $bj; CPUS=12-13 ./run.sh $1 $2 SYNCHRONOUS > out/log-$1-$2-SYNCHRONOUS.txt 2>&1; done
  for M in SYNCHRONOUS ASYNCHRONOUS; do TAG=proptype CPUS=12-13 ./run.sh 03635fd1fb 21 $M "ALTER PROPERTY TYPE" > out/log-proptype-$M.txt 2>&1; done
}
laneB() {
  while docker ps --format '{{.Names}}' | grep -q gschema-03635fd1fb-21-ASYNC; do sleep 10; done
  for bj in "e5040d0339 21" "03635fd1fb 25" "e5040d0339 25"; do set -- $bj; CPUS=14-15 ./run.sh $1 $2 ASYNCHRONOUS > out/log-$1-$2-ASYNCHRONOUS.txt 2>&1; done
}
laneA & laneB & wait
echo QUEUE DONE > out/queue-done.txt

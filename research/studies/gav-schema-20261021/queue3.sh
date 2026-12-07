#!/usr/bin/env bash
# REMOVE WHEN: see GavSchema.java. Lanes share cores 12-15 (the runs mostly wait for the view): the first two runs (main/21, 26.10.2/21 SYNCHRONOUS and main/21
# ASYNCHRONOUS) were started by hand or by earlier queues.
cd "$(dirname "$0")"
run() { CPUS=$1 ./run.sh $2 $3 $4 > out/log-$2-$3-$4.txt 2>&1; }
waitfor() { while docker ps --format '{{.Names}}' | grep -q "$1"; do sleep 10; done; }
( waitfor gschema-e5040d0339-21-SYNC; run 12-13 03635fd1fb 25 SYNCHRONOUS; run 12-13 e5040d0339 25 SYNCHRONOUS
  for M in SYNCHRONOUS ASYNCHRONOUS; do TAG=proptype CPUS=12-13 ./run.sh 03635fd1fb 21 $M "ALTER PROPERTY TYPE" > out/log-proptype-$M.txt 2>&1; done ) &
( waitfor gschema-03635fd1fb-21-ASYNC; run 14-15 e5040d0339 21 ASYNCHRONOUS ) &
( run 14-15 03635fd1fb 25 ASYNCHRONOUS ) &
( run 12-13 e5040d0339 25 ASYNCHRONOUS ) &
wait
echo QUEUE DONE > out/queue-done.txt

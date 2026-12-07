#!/usr/bin/env bash
# queue-repro.sh: the Part 2 main/JDK 25 rerun of the revised repro, then the vector repro matrix; each run waits for the cores-6-7 flock
G=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/graphbatch-caller-tx-20261005
V=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/vector-under-load-20261005
(cd $G && ./run.sh src/GraphBatchCallerTx.java main 25 > out/GraphBatchCallerTx-main-jdk25.txt 2>&1; echo "done part2 main 25 v2 $(date -u +%TZ)")
cd $V
for arm in "main 25 insert" "main 21 insert" "main 21 delete" "oct 25 insert" "oct 25 delete" "oct 21 insert" "oct 21 delete"; do
  set -- $arm
  ./repro.sh src/VectorSearchDuringCompaction.java $1 $2 $3 > out/repro/VectorSearchDuringCompaction-$3-$1-jdk$2.txt 2>&1
  echo "done repro $3 $1 $2 $(date -u +%TZ)"
done

#!/bin/bash
# REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-diagnosis-20261021
while [ ! -f $D/out/run_all.done ]; do sleep 20; done
echo "jv start $(date +%T) $(free -m | awk '/Mem/{print $7}') MB available" >> $D/out/run_all.log
$D/src/run_in_docker.sh pqdiag-jv JvBench /data/sift_train.npy /data/sift_test.npy /data/sift_neighbors.npy /out/jvector.jsonl /work > $D/out/jvector.log 2>&1
touch $D/out/jv.done

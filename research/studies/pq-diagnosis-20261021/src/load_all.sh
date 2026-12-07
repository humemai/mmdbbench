#!/bin/bash
# REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-diagnosis-20261021
$D/src/run_in_docker.sh pqdiag-load ArcadeLoad /work/base_default /data/sift_train.npy 1000000 0 > $D/out/load_default.log 2>&1
$D/src/run_in_docker.sh pqdiag-load ArcadeLoad /work/base_b1 /data/sift_train.npy 1000000 1 > $D/out/load_b1.log 2>&1
echo done > $D/out/load.done

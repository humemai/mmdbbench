#!/usr/bin/env bash
set -u
H=$(cd "$(dirname "$0")" && pwd)
export G1_EXTRA="--calls 10" G1_JVM_ARGS="-Xms480m -XX:ActiveProcessorCount=2"
for rep in 1 2 3 4 5 6 7 8; do
  G1_OUT=$H/results-blocksize/A bash $H/run.sh mem 1 A$rep=$BUILD_SCRATCH/bindings-post1-glue-ab-20261109/x/A-jvm
  for ch in 100000 8192 4096 2048; do
    G1_BULK_CHUNK=$ch G1_OUT=$H/results-blocksize/C$ch bash $H/run.sh mem 1 C$rep=$BUILD_SCRATCH/bindings-g1-regression-20261110/x/C-jvm
  done
done

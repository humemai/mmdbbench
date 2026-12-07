#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# usage: run_seq.sh <jars-sha> <label> <seq_a.sh|seq_b.sh>: the whole sequence in ONE container under one hold of quiet_build's lock. Laptop only: cores 12-15, 6g, nice 10.
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/dense-tail-20261021
JARS=$BUILD_SCRATCH/jars-$1/arcadedb-lib; WORK=${WORK:-$BUILD_SCRATCH/dense-tail-work}; mkdir -p $WORK $D/classes $D/out
exec $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh docker run --rm --name "dt-$2-${3%.sh}" --cpuset-cpus 12-15 --user 1000:1000 --memory 6g -e L=$2 \
  -v $JARS:/alib:ro -v ~/bench-data/dense1m:/data:ro -v $D/src:/src:ro \
  -v $D/out:/out -v $WORK:/work -v $D/classes:/classes eclipse-temurin:25-jdk bash /src/$3

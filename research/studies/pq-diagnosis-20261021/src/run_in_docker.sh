#!/bin/bash
# REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
# usage: run_in_docker.sh <container-name> <main-class> <args...>   (work dir /work = $WORK, data /data, out /out)
NAME=$1; shift
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-diagnosis-20261021
LIB=$BUILD_SCRATCH/jars-7691ae7571/arcadedb-lib
WORK=${WORK:-$BUILD_SCRATCH/pq-diag-work}
mkdir -p $WORK
exec nice -n 10 docker run --rm --name "$NAME" --cpuset-cpus 4,5,8,9,12,13 --user 1000:1000 --memory 6g \
  -v $LIB:/alib:ro -v ~/bench-data/dense1m:/data:ro -v $D/src:/src:ro -v $D/out:/out -v $WORK:/work \
  -v $D/classes:/classes eclipse-temurin:25-jdk \
  java -Xmx4g -Xms1g --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/classes:/alib/*" "$@"

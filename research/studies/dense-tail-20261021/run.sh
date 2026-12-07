#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# usage: run.sh <jars-sha> <container-name> <jvm-opts-string|-> <main-class> <args...>
# Laptop only: cores 12-15, 6g, nice 10, through quiet_build.sh (one heavy job at a time). Work dir /work = $WORK, data /data (dense1m), out /out.
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/dense-tail-20261021
JARS=$BUILD_SCRATCH/jars-$1/arcadedb-lib; NAME=$2; OPTS=$3; shift 3
[ "$OPTS" = "-" ] && OPTS=""
WORK=${WORK:-$BUILD_SCRATCH/dense-tail-work}; mkdir -p $WORK $D/classes
exec $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh docker run --rm --name "$NAME" --cpuset-cpus 12-15 --user 1000:1000 --memory 6g \
  -v $JARS:/alib:ro -v ~/bench-data/dense1m:/data:ro -v $D/src:/src:ro -v $D/out:/out -v $WORK:/work -v $D/classes:/classes eclipse-temurin:25-jdk \
  java -Xmx4g -Xms2g -XX:FlightRecorderOptions:stackdepth=64 $OPTS --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/classes:/alib/*" "$@"

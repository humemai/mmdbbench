#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/dense-tail-20261021
mkdir -p $D/classes
exec docker run --rm --user 1000:1000 --cpuset-cpus 12 --memory 1g -v $BUILD_SCRATCH/jars-${1:-2eed9d4a93}/arcadedb-lib:/alib:ro -v $D/src:/src:ro -v $D/classes:/classes eclipse-temurin:25-jdk \
  javac --add-modules jdk.incubator.vector -cp "/alib/*" -d /classes /src/Npy.java /src/DenseTail.java /src/JvBuild.java

#!/bin/bash
# usage: run.sh <jdk 21|25> <build main|rel> <variant> <mode> [args...]  -> runs in docker, D must exist
D=${D:-$(cat $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/discussion-9391-20261018/D.txt)}; export D
JDK=$1; BUILD=$2; shift 2
HERE=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/discussion-9391-20261018
case $BUILD in main) LIB=~/build-scratch/jars-5fbf2c0ff8/arcadedb-lib;; rel) LIB=~/build-scratch/jars-e5040d0339/arcadedb-lib;; esac
FLAGS="-Xmx2g --add-modules=jdk.incubator.vector"; [ $JDK = 25 ] && FLAGS="$FLAGS -XX:+UseCompactObjectHeaders"
EXTRA=${JFR:+-XX:StartFlightRecording=filename=/d/$JFR,settings=profile}
while :; do av=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $((av-4)) -ge 8 ] && break; sleep 10; done
cd $HERE && docker run --rm --name d9391-$$ --cpuset-cpus 4-11 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D/$BUILD:/d" -v "$LIB:/alib:ro" -v "$PWD:/src:ro" eclipse-temurin:$JDK-jdk java $FLAGS $EXTRA -cp '/alib/*' /src/Prog.java /d "$@"

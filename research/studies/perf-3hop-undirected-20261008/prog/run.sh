#!/bin/bash
# usage: run.sh <lib dir> <jdk 25|21> <gav 0|1> <mode> [variant]   (docker, cores 12-15, -m 4g, -Xmx2g)
LIB=$1; JDK=$2; GAV=$3; MODE=$4; VAR=$5
HERE=$(cd $(dirname $0) && pwd)
CSV=$(echo $HOME/bench-data/ldbc/sf1/social*/dynamic)
W=$(mktemp -d $HOME/build-scratch/hop3/w.XXXXXX)
FLAG=""; [ "$JDK" = 25 ] && FLAG="-XX:+UseCompactObjectHeaders"
docker run --rm --cpuset-cpus 12-15 -m 4g --user $(id -u):$(id -g) \
  -v $HERE:/prog:ro -v $W:/work -v $LIB:/jars:ro -v $CSV:/csv:ro eclipse-temurin:$JDK-jdk bash -c "
  set -e; mkdir -p /work/cls; CP=\"\$(ls /jars/arcadedb-engine-*.jar):\$(ls /jars/*.jar | grep -v '/arcadedb-' | tr '\n' ':')\"
  javac -cp \"\$CP\" -d /work/cls /prog/Hop3.java
  java $FLAG -Xms2g -Xmx2g -cp \"/work/cls:\$CP\" Hop3 /csv /work/db $GAV $MODE $VAR 2>/work/stderr.txt"; tail -3 $W/stderr.txt >&2
rm -rf $W

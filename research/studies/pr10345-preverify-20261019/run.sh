#!/bin/bash
# REMOVE WHEN: PR ArcadeData/arcadedb#10345 is merged or closed and its pre-verify comment is posted.
# run.sh <jarsSHA10> <jdk 21|25> ; output: out-<sha>-<jdk>.txt
D=$(cd "$(dirname "$0")" && pwd); SHA=$1; J=$2; S=$HOME/build-scratch/iso-probe-$SHA-$J
rm -rf $S; mkdir -p $S/data
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp --cpuset-cpus 12-13 -m 3g \
  -v ~/build-scratch/jars-$SHA/arcadedb-lib:/alib:ro -v $D:/work:ro -v $S:/data -w /data \
  eclipse-temurin:$J-jdk java -Xmx2g $( [ $J = 25 ] && echo -XX:+UseCompactObjectHeaders ) -cp "/alib/*" /work/Probe.java /data/data > $D/out-$SHA-$J.txt 2>&1
grep -q '^EMBEDDED' $D/out-$SHA-$J.txt || { echo INCOMPLETE; tail -20 $D/out-$SHA-$J.txt; }
rm -rf $S

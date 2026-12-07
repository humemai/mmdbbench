#!/bin/bash
# REMOVE WHEN: our #10337 is verified on PR #10345's merge d21784c4d8 and commented. run-sha.sh <sha10> <jdk>: Probe.java on those jars -> out-<sha10>-<jdk>.txt
set -e
D=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
W=$HOME/build-scratch/iso-probe-$S-$J; rm -rf "${W:?}"; mkdir -p "$W/data"
docker run --rm --name iso-probe-$S-$J --user $(id -u):$(id -g) -e HOME=/tmp --cpuset-cpus 10-11 -m 3g \
  -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $D:/work:ro -v $W:/data -w /data \
  eclipse-temurin:$J-jdk java -Xmx2g $X -cp "/alib/*" /work/Probe.java /data/data > $D/out-$S-$J.txt 2>&1
rm -rf "${W:?}"
grep -q '^EMBEDDED' $D/out-$S-$J.txt || { echo "INCOMPLETE"; tail -30 $D/out-$S-$J.txt; exit 1; }
grep -E '^(db default|HTTP|EMBEDDED)' $D/out-$S-$J.txt

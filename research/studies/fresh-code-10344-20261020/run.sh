#!/usr/bin/env bash
# REMOVE WHEN: see UniqueBuildDiff.java. run.sh <sha10> <jdk> <N> <threshold|default>: output out/<sha>-<jdk>-<N>-<threshold>.txt
H=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; N=$3; T=$4; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; P=""; [ "$T" != default ] && P="-Darcadedb.index.buildSortedUniqueMinRecords=$T"
mkdir -p "$H/out"; D=$(mktemp -d ~/build-scratch/ubd-XXXX)
timeout 1800 docker run --rm --cpuset-cpus 8-11 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X $P --add-modules=jdk.incubator.vector -cp '/alib/*' /src/UniqueBuildDiff.java /d/db $N 2>&1 | grep -ao "RESULT.*\|Exception in thread.*\|error:.*" > "$H/out/$S-$J-$N-$T.txt"
rm -rf "${D:?}"

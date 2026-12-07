#!/usr/bin/env bash
# REMOVE WHEN: see GavWriteLoad.java. run.sh <sha10> <mode> <stale 0|1> <secs> <wps> [cpus]: one run, JDK 25, appends to out/<sha>-<mode>-s<stale>-<wps>.txt
H=$(cd "$(dirname "$0")" && pwd); S=$1; M=$2; ST=$3; SEC=$4; W=$5; C=${6:-6-7}; mkdir -p "$H/out"; D=$(mktemp -d ~/build-scratch/gavwl-XXXX)
docker run --rm --cpuset-cpus "$C" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavWriteLoad.java /d/db $M $ST $SEC $W 2>&1 | grep -a -E "RESULT|Exception" >> "$H/out/$S-$M-s$ST-$W.txt"
rm -rf "${D:?}"

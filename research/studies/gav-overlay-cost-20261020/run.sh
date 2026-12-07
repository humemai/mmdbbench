#!/usr/bin/env bash
# REMOVE WHEN: see GavOverlayCost.java. run.sh <sha10> <mode> <k> [cpus]: one run, JDK 25, output out/<sha>-<mode>-<k>.txt (appended).
H=$(cd "$(dirname "$0")" && pwd); S=$1; M=$2; K=$3; C=${4:-6-7}; mkdir -p "$H/out"
D=$(mktemp -d ~/build-scratch/gavov-XXXX)
docker run --rm --cpuset-cpus "$C" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavOverlayCost.java /d/db $M $K 2>&1 | grep -a -E "^engine|RESULT|Exception" >> "$H/out/$S-$M-$K.txt"
rm -rf "${D:?}"

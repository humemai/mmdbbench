#!/usr/bin/env bash
# REMOVE WHEN: see GavOverlayDel.java. run.sh <sha10> <mode> [cpus]: one run, JDK 25, output out/<sha>-<mode>.txt (appended). Allocation
# figures only; any timing claim from this goes through tools/ab.py first.
H=$(cd "$(dirname "$0")" && pwd); S=$1; M=$2; C=${3:-6-7}; mkdir -p "$H/out"
D=$(mktemp -d ~/build-scratch/gavdel-XXXX)
docker run --rm --cpuset-cpus "$C" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavOverlayDel.java /d/db $M 2>&1 | grep -a -E "^engine|RESULT|Exception|Error" >> "$H/out/$S-$M.txt"
rm -rf "${D:?}"

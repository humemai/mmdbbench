#!/usr/bin/env bash
# REMOVE WHEN: the stale Graph Analytical View property finding is filed and verified on its fix. run.sh <sha10> <jdk> <mode>
CPUS=${CPUS:-8-9}
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; M=$3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
D=$(mktemp -d ~/build-scratch/gav-stale-XXXX); mkdir -p "$HERE/out"
docker run --rm --name gstale-$B-$J-$$ --cpuset-cpus "$CPUS" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavStaleProp.java /d/db $M 2>&1 | grep -a -o "RESULT.*" > "$HERE/out/$B-$J-$M.txt"
rm -rf "$D"; F="$HERE/out/$B-$J-$M.txt"; grep -q "no edit | after reopen" "$F" || { echo "INCOMPLETE OUTPUT ($(wc -l < "$F") lines)"; exit 1; }; grep -c WRONG "$F"

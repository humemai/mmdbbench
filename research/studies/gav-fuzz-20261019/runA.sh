#!/usr/bin/env bash
# REMOVE WHEN: the commits-right-after-CREATE finding is filed and verified on its fix. runA.sh <sha10> <jdk> <mode> <wait ms> <repeats>: full log in out/A-*.log
CPUS=${CPUS:-8-9}
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; shift 2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
D=$(mktemp -d ~/build-scratch/gav-fuzz/run-XXXX); F="$HERE/out/A-$B-$J-$(echo "$@" | tr " " "-").log"
docker run --rm --name gfA-$B-$J-$$ --cpuset-cpus "$CPUS" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavBuildHandoff.java /d/db "$@" > "$F" 2>&1
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE OUTPUT, see $F"; exit 1; }
echo "$B jdk$J $* | $(grep -a -o 'wrong once READY.*' "$F") | dropped deliveries (Cannot deliver): $(grep -c 'Cannot deliver a committed change' "$F")"

#!/usr/bin/env bash
# REMOVE WHEN: the Cypher write candidates of 2026-10-17 are filed or dropped.
# run-me.sh PROGRAM(no .java) SHA10 JDK: one run in docker on cores 6-7 -> out/me-PROGRAM-SHA10-JDK.txt
cd "$(dirname "$0")"; P=$1; S=$2; J=$3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; D=$(mktemp -d ~/build-scratch/cw-XXXX)
docker run --rm --name "cw-mine-$P-$S-$J" --cpuset-cpus 6-7 -m 4g --memory-swap 4g --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$D:/d" -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$PWD:/src:ro" eclipse-temurin:$J-jdk \
  java -Xmx2g $X --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*' /src/$P.java /d 2>/dev/null | grep "^RESULT" > "out/me-$P-$S-$J.txt"
rm -rf "$D"; echo "$P $S $J: $(wc -l < out/me-$P-$S-$J.txt) lines"

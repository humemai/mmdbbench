#!/usr/bin/env bash
# REMOVE WHEN: the GAV triangle-count issue is filed and verified on its fix. usage: run.sh SHA10 JDK
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
D=$(mktemp -d ~/build-scratch/gtr-XXXX)
docker run --rm --name gtr-$J-$$ --cpuset-cpus 4-7 -m 6g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx4g $X --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/GavTriangleRows.java /d 2>&1 \
  | grep -aoE "java=.*|(no view|with view|control).*" > "$HERE/out-$B-$J.txt"
rm -rf "$D"; cat "$HERE/out-$B-$J.txt"

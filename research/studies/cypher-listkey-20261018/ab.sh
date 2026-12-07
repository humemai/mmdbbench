#!/usr/bin/env bash
# REMOVE WHEN: the #10254 PR is merged and verified. usage: ab.sh LABEL JDK [PATCHDIR] -> out/ab-LABEL-JDK.txt (main a2c54ef20f jars, patch classes first)
HERE=$(cd "$(dirname "$0")" && pwd); L=$1; J=$2; P=${3:-}; LIB=$HOME/build-scratch/jars-a2c54ef20f/arcadedb-lib
X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; CP='/alib/*'; M=""; [ -n "$P" ] && { CP="/patch:/alib/*"; M="-v $P:/patch:ro"; }
D=$(mktemp -d ~/build-scratch/lkab-XXXX)
docker run --rm --name lkab-$J-$$ --cpuset-cpus 8-11 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$LIB:/alib:ro" $M -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp "$CP" /src/ListGroupingKey.java /d 2>&1 | grep -a "^RESULT" > "$HERE/out/ab-$L-$J.txt"
rm -rf "$D"; cat "$HERE/out/ab-$L-$J.txt"

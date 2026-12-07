#!/usr/bin/env bash
# usage: run.sh JARS_DIR JDK_IMAGE TAG SEED N ; one container at a time on cores 12-15
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/fulltext-20261017
JARS=$1; IMG=$2; TAG=$3; SEED=$4; N=$5
mkdir -p $D/out $D/db-$TAG
docker run --rm --name "ftx-$TAG" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g \
  -v "$JARS":/alib:ro -v "$D":/w -w /w "$IMG" \
  java $JOPT $([ "$IMG" = eclipse-temurin:25-jdk ] && echo -XX:+UseCompactObjectHeaders) -Xmx2g -cp '/alib/*' Ft.java $SEED $N /w/db-$TAG > $D/out/$TAG.txt 2>&1
rm -rf $D/db-$TAG

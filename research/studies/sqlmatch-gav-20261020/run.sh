#!/usr/bin/env bash
# REMOVE WHEN: see SqlMatchGav.java. run.sh <sha10> <jdk> <mode> [sub|suball|flat]: one run, output out/<sha>-<jdk>-<mode>[-<variant>].txt.
H=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; M=$3; V=${4:-}; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"; mkdir -p "$H/out"; D=$(mktemp -d ~/build-scratch/smg-XXXX)
docker run --rm --cpuset-cpus ${ARC_CPUS:-14-15} -m 2g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx1g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/SqlMatchGav.java /d $M $V 2>&1 | grep -a -E "^engine|RESULT|Exception" | sed 's/.*RESULT/RESULT/' > "$H/out/$S-$J-$M${V:+-$V}.txt"
rm -rf "${D:?}"

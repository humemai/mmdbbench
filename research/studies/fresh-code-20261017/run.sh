#!/usr/bin/env bash
# REMOVE WHEN: candidates filed or dropped. run.sh PROGRAM(no .java) [JARS_SHA=a759246daa] [JDK=25]: runs one repro in docker on cores 6-7 only, output to out/PROGRAM-SHA-JDK.txt.
P=$1; S=${2:-a759246daa}; J=${3:-25}; D="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$D/out" ~/build-scratch/fresh-code-20261017/db-$P-$S-$J
EXTRA=""; [ "$J" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout 170 docker run --rm --cpuset-cpus 6-7 -m 4g --memory-swap 4g --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib":/alib:ro -v "$D":/src:ro -v "$HOME/build-scratch/fresh-code-20261017/db-$P-$S-$J":/db eclipse-temurin:$J-jdk \
  java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector -cp '/alib/*' /src/$P.java /db/d 2>&1 | grep -v "^WARNING\|GraalPolyglot\|^$" > "$D/out/$P-$S-$J.txt"
echo "$P $S jdk$J: $(grep -c '| BAD' "$D/out/$P-$S-$J.txt") BAD, $(wc -l < "$D/out/$P-$S-$J.txt") lines"

#!/usr/bin/env bash
# REMOVE WHEN: the fresh-code-20261018 findings are filed or closed. run.sh PROGRAM(no .java) [JARS_SHA=ffc4de1c4c] [JDK=25]: one repro in docker on cores 12-15, output to out/PROGRAM-SHA-JDK.txt.
P=$1; S=${2:-ffc4de1c4c}; J=${3:-25}; D="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$D/out"
while [ "$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)" -lt 12 ]; do sleep 10; done
DB=$HOME/build-scratch/fresh-code-20261018/db-$P-$S-$J; rm -rf "$DB"; mkdir -p "$DB"
EXTRA=""; [ "$J" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
timeout 230 docker run --rm --name fc18-$P-$S-$J --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 3g -e HOME=/tmp -w /tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib":/alib:ro -v "$D":/work:ro -v "$DB":/db eclipse-temurin:$J-jdk \
  java -Xmx2g $EXTRA -Dpolyglot.engine.WarnInterpreterOnly=false --add-modules=jdk.incubator.vector -cp '/alib/*' /work/$P.java /db/d 2>&1 | grep -v "^WARNING\|GraalPolyglot\|^$" > "$D/out/$P-$S-$J.txt"
echo "$P $S jdk$J: $(grep -c '| BAD' "$D/out/$P-$S-$J.txt") BAD, $(wc -l < "$D/out/$P-$S-$J.txt") lines"

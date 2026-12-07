#!/usr/bin/env bash
# REMOVE WHEN: candidates filed or dropped. run.sh PROGRAM(no .java) JARS_SHA: one repro in docker on cores 4-7 only (check docker ps first), output to out/PROGRAM-SHA[-TAG].txt.
P=$1; S=$2; T=${3:+-$3}; D="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$D/out" ~/build-scratch/fresh-code-20261018d/db-$P-$S$T
timeout 1500 docker run --rm --cpuset-cpus 4-7 -m 5g --memory-swap 5g -w /tmp --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib":/alib:ro -v "$D":/src:ro -v "$HOME/build-scratch/fresh-code-20261018d/db-$P-$S$T":/db eclipse-temurin:25-jdk \
  java -Xmx3g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/$P.java /db/d 2>&1 | grep -v "^WARNING\|GraalPolyglot\|^$" > "$D/out/$P-$S$T.txt"
echo "$P $S: $(grep -c '| BAD' "$D/out/$P-$S$T.txt") BAD, $(grep -c '^RESULT' "$D/out/$P-$S$T.txt") cases, $(wc -l < "$D/out/$P-$S$T.txt") lines"

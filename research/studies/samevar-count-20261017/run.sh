#!/usr/bin/env bash
# run.sh JARS_SHA JDK: compile and run SameVarGroupedCount against ~/build-scratch/jars-<sha>, cores 12-15. REMOVE WHEN: the issue is filed and fixed.
S=$1; J=$2; cd "$(dirname "$0")"; rm -rf cls-$S-$J; mkdir -p cls-$S-$J ~/build-scratch/samevar
L=$HOME/build-scratch/jars-$S/arcadedb-lib
EXTRA=""; [ "$J" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 4g -v $PWD:/w -v $L:/alib:ro -v ~/build-scratch/samevar:/db -w /w eclipse-temurin:$J-jdk \
  sh -c "javac -nowarn -cp '/alib/*' -d cls-$S-$J SameVarGroupedCount.java && java $EXTRA -Xmx2g --add-modules=jdk.incubator.vector -cp '/alib/*:cls-$S-$J' SameVarGroupedCount /db/sv-$S-$J" 2>&1 | grep -v "^WARNING\|GraalPolyglot\|^$"

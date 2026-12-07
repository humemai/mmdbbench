#!/usr/bin/env bash
# REMOVE WHEN: the verification comment for ArcadeData/arcadedb#10565 is posted or dropped.
# run_all.sh SHA10: TsMin, TsBound (JDK 25, docker cores 12-15, -m 4g) and the Cypher probes over ~/build-scratch/jars-SHA10, outputs in logs/. Light probes, run directly niced.
set -u; H=$(cd "$(dirname "$0")" && pwd); F=$H/../fresh-code-7f65a6e642-20261022; S=$1; L=$H/logs; mkdir -p $L ~/build-scratch/hunt7f65
for P in TsMin TsBound; do
  D=$(mktemp -d ~/build-scratch/hunt7f65/run-XXXX)
  docker run --rm --name v10565-$S-$P-$$ --cpuset-cpus 12-15 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$F:/src:ro" \
    eclipse-temurin:25-jdk nice -n 10 java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/$P.java /d/db > $L/$P-$S.txt 2>&1
  rm -rf $D
done
$F/cy_arc.sh $S $H/issue559.jsonl $L/arc-issue559-$S.jsonl 25
$F/cy_arc.sh $S $F/min.jsonl $L/arc-min-$S.jsonl 25
$F/cy_arc.sh $S $F/min2.jsonl $L/arc-min2-$S.jsonl 25
$F/cy_arc.sh $S $F/cy.jsonl $L/arc-cy-$S.jsonl 25
touch $L/runall-$S.done

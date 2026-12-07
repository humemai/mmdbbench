#!/usr/bin/env bash
# REMOVE WHEN: see run_all.sh. run_tsissue.sh SHA10: TsIssue over ~/build-scratch/jars-SHA10 -> logs/TsIssue-SHA10.txt
set -u; H=$(cd "$(dirname "$0")" && pwd); S=$1; D=$(mktemp -d ~/build-scratch/hunt7f65/run-XXXX)
docker run --rm --name v10565-$S-TsIssue-$$ --cpuset-cpus 12-15 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk nice -n 10 java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/TsIssue.java /d/db > $H/logs/TsIssue-$S.txt 2>&1
rm -rf $D

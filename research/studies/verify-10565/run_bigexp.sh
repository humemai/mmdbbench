#!/usr/bin/env bash
# REMOVE WHEN: see BigExp.java. run_bigexp.sh SHA10: BigExp over ~/build-scratch/jars-SHA10 -> logs/BigExp-SHA10.txt
set -u; H=$(cd "$(dirname "$0")" && pwd); S=$1; D=$(mktemp -d ~/build-scratch/hunt7f65/run-XXXX)
docker run --rm --name v10565-$S-BigExp-$$ --cpuset-cpus 12-15 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk nice -n 10 java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/BigExp.java /d/db > $H/logs/BigExp-$S.txt 2>&1
rm -rf $D

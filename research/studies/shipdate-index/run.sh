#!/bin/bash
# run.sh <rows> <reps> [maxPageRAM MB]: Temurin 25 + compact object headers, then Temurin 21, cores 0-3, 4g heap
rows=$1; reps=$2; cache=${3:-256}
COMMON="-Xms4g -Xmx4g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED -Darcadedb.maxPageRAM=$cache"
for arm in "eclipse-temurin:25-jdk -XX:+UseCompactObjectHeaders" "eclipse-temurin:21-jdk"; do
  set -- $arm; echo "== $1 ${2:-} rows=$rows maxPageRAM=${cache}MB"
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 8g -e HOME=/w -v $PWD:/w -w /w $1 \
    java $COMMON ${2:-} -cp '/w/lib/*:/w/cls' ShipdateIndexScale /w/db $rows $reps 2>&1 | grep -oE 'RESULT.*|answers identical.*|Q1 with.*|Q1 without.*|[0-9.]+-SNAPSHOT.*rows loaded.*|[A-Za-z]+Exception.*'
done

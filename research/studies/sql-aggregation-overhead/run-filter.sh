#!/usr/bin/env bash
# run-filter.sh [image] [rows] [reps] [cpus]: ParallelFilterProbe at 1 and 4 buckets, Temurin 25 + compact headers and 21.
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; ROWS=${2:-2000000}; REPS=${3:-7}; CPUS=${4:-0-3}
cd "$(dirname "$0")"; W=~/build-scratch/aggfilter; rm -rf libf clsf "$W"; mkdir -p libf clsf "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." libf/ >/dev/null; docker rm -v "$cid" >/dev/null
echo "image $IMG $(unzip -p libf/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) cpus $CPUS"
COMMON="-Xms4g -Xmx4g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/w -v "$PWD":/w -w /w eclipse-temurin:21-jdk javac -nowarn -cp '/w/libf/*' -d /w/clsf TpchAggProfile.java ParallelFilterProbe.java 2>&1 | grep -v '^Note' || true
ls clsf/ParallelFilterProbe.class >/dev/null
for jdk in "25 -XX:+UseCompactObjectHeaders" "21"; do
  set -- $jdk
  for b in 1 4; do
    echo "=== jdk $1 ${2:-} buckets $b"
    docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 8g -e HOME=/w -v "$PWD":/w -v "$W":/db -w /w eclipse-temurin:$1-jdk \
      java $COMMON ${2:-} -cp "/w/libf/*:/w/clsf" ParallelFilterProbe /db/agg "$ROWS" "$b" "$REPS" 2>&1 \
      | grep -oE 'RESULT.*|buckets [0-9]+, cores.*|^\s+\+ .*|[A-Za-z.]*Exception.*'
  done
done
rm -rf libf clsf "$W"

#!/usr/bin/env bash
# run-parallel.sh [image] [rows] [reps]: TpchAggParallel at 1 and 4 buckets, Temurin 25 + compact headers and 21,
# cores 0-3, 4g heap, the image's own jars.
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; ROWS=${2:-2000000}; REPS=${3:-5}
cd "$(dirname "$0")"; W=~/build-scratch/aggpar; rm -rf libp clsp "$W"; mkdir -p libp clsp "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." libp/ >/dev/null; docker rm -v "$cid" >/dev/null
echo "image $IMG $(unzip -p libp/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber)"
COMMON="-Xms4g -Xmx4g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/w -v "$PWD":/w -w /w eclipse-temurin:21-jdk javac -nowarn -cp '/w/libp/*' -d /w/clsp TpchAggProfile.java TpchAggParallel.java 2>&1 | grep -v "^Note" || true; ls clsp/TpchAggParallel.class >/dev/null
for jdk in "25 -XX:+UseCompactObjectHeaders" "21"; do
  set -- $jdk
  for b in 1 4; do
    echo "=== jdk $1 ${2:-} buckets $b"
    docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 8g -e HOME=/w -v "$PWD":/w -v "$W":/db -w /w eclipse-temurin:$1-jdk \
      java $COMMON ${2:-} -cp "/w/libp/*:/w/clsp" TpchAggParallel /db/agg "$ROWS" "$b" "$REPS" 2>&1 \
      | grep -oE 'RESULT.*|buckets [0-9]+ \[.*|ArcadeDB.*rows loaded.*|[0-9.]+-SNAPSHOT.*loaded.*|^\s+\+ .*|[A-Za-z.]*Exception.*'
  done
done
rm -rf libp clsp "$W"

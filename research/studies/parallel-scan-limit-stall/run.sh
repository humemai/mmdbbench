#!/usr/bin/env bash
# run.sh <nDocs> <pageSize> <unclosed|closed> [jdk] [cpus]
set -e
N=${1:-100000}; P=${2:-5000}; MODE=${3:-unclosed}; JDK=${4:-25}; CPUS=${5:-0-3}
IMG=${IMG:-arcadedata/arcadedb:26.10.1-SNAPSHOT}
cd "$(dirname "$0")"; W=~/build-scratch/parallel-scan-limit-stall; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "${ENGINE_JAR:-}" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK cpus $CPUS n $N page $P mode $MODE"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 8g -e HOME=/w -v $PWD:/w -v $W:/db -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls ParallelScanLimitStall.java 2>&1 | grep -v '^Note' || true
ls cls/ParallelScanLimitStall.class >/dev/null
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xms2g -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
  -cp "/w/lib/*:/w/cls" ParallelScanLimitStall /db/s "$N" "$P" "$MODE" 2>&1 \
  | grep -oE 'engine .*|RESULT.*|  ArcadeDB-Parallel.*|  page-reader.*|[A-Za-z.]*Exception.*' || true
rm -rf lib cls "$W"

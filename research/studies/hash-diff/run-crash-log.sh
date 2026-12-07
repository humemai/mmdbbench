#!/usr/bin/env bash
# run.sh [image] [jdk] [cpus]: HashDeleteCrash on disk (~/build-scratch); ENGINE_JAR swaps the engine; N, BUCKETS, JOPTS.
IMG=${1:-arcadedb-snap:cb43e1e062}; JDK=${2:-25}; CPUS=${3:-4-15}; shift 3 2>/dev/null
cd "$(dirname "$0")"; W=~/build-scratch/hash-diff; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 8g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls HashDeleteCrash.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx6g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' HashDeleteCrash /disk/db ${N:-300000} ${KEYS:-1000} ${PCT:-10} "$@" 2>&1 \
  > full.log 2>&1; grep -E "^RESULT|Exception|Error" full.log | head -40
rm -rf lib cls "$W" log

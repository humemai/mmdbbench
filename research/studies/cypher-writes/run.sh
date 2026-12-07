#!/usr/bin/env bash
# run.sh [image] [jdk] [cpus]: CypherWrites (the same graph load through each write path) on disk (~/build-scratch).
# Each mode runs in its own JVM, twice (the first run warms it); N rows (default 200000), batch B (default 1000).
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-4-15}
cd "$(dirname "$0")"; W=~/build-scratch/cypher-writes; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 6g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls CypherWrites.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
for m in ${MODES:-api sql cypher-row cypher-unwind cypher-merge}; do
  $RUN java -Xmx4g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' CypherWrites /disk ${N:-200000} ${B:-1000} "$m,$m" 2>&1 \
    | grep '^RESULT'
done
[ -n "$KEEP" ] && cp "$W"/*.jfr . 2>/dev/null; rm -rf lib cls "$W"

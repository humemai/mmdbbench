#!/usr/bin/env bash
# run-refill.sh <image> <jdk> <cpus> <n> <random|contiguous> <chunks> <pauseMs>: BulkRefill on disk (~/build-scratch).
set -e
IMG=$1; JDK=$2; CPUS=$3; shift 3
cd "$(dirname "$0")"; W=~/build-scratch/bulk-refill; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 6g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls BulkRefill.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx2g $EXTRA --add-opens=java.base/java.lang=ALL-UNNAMED --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' BulkRefill /disk/db "$@" 2>&1 | grep "^RESULT"
rm -rf lib cls "$W"

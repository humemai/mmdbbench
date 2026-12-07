#!/usr/bin/env bash
# run.sh [image] [jdk] [cpus] [extra args]: TraverseCost on disk (~/build-scratch); ENGINE_JAR swaps the engine; JOPTS for JFR.
IMG=${1:-arcadedb-snap:cb43e1e062}; JDK=${2:-25}; CPUS=${3:-4-15}; shift 3 2>/dev/null
cd "$(dirname "$0")"; W=~/build-scratch/traverse-cost; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 6g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls TraverseCost.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx4g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' TraverseCost /disk/db ${N:-200000} ${D:-5} ${P:-100} "$@" 2>&1 \
  | grep -E '^RESULT|Exception|Error' | head -30
rm -rf lib cls "$W" log

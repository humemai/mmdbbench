#!/usr/bin/env bash
# run.sh [image] [jdk] [cpus]: PlannerProbe2 (OR, IN, composite prefixes, Cypher forms; answers checked) on disk (~/build-scratch).
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-4-15}
cd "$(dirname "$0")"; W=~/build-scratch/planner-probe2; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 6g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls PlannerProbe2.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx4g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' PlannerProbe2 /disk/db ${N:-1000000} 2>&1 \
  | grep '^RESULT'
rm -rf lib cls "$W"

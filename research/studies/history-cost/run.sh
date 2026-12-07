#!/usr/bin/env bash
# run.sh [image] [jdk] [cpus]: HistoryCost on disk (a bind mount under ~/build-scratch). N=1000000, R=200 by default;
# ENGINE_JAR=path swaps in an engine jar built elsewhere (the buildNumber line names it).
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-4-15}
cd "$(dirname "$0")"; W=~/build-scratch/history-cost; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK cpus $CPUS"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 12g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls HistoryCost.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx8g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' HistoryCost /disk/db ${N:-1000000} ${R:-200} 2>&1 \
  | grep -vE 'WARNI|^WARNING|Truffle|polyglot|JVMCI|graalvm|--log|Configure logging|^\[To|^\* |guest application|WarnInterpreterOnly'
rm -rf lib cls "$W"

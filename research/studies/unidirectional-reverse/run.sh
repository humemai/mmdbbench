#!/usr/bin/env bash
# run.sh [image] [jdk] [cpus]: UnidirectionalReverse on the image's jars (ENGINE_JAR=... swaps the engine jar).
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-4-15}
cd "$(dirname "$0")"; W=~/build-scratch/unidi-reverse; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
# ENGINE_JAR=path: swap in an engine jar built elsewhere (a PR head); the buildNumber line below names it
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 4g -e HOME=/w -v $PWD:/w -v $W:/db -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls UnidirectionalReverse.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' UnidirectionalReverse /db 2>&1 \
  | grep -vE 'WARNI|INFO|^WARNING|Truffle|polyglot|JVMCI|graalvm|--log|Configure logging|^\[To|^\* |guest application|WarnInterpreterOnly'
rm -rf lib cls "$W"

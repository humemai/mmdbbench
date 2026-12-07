#!/usr/bin/env bash
# run.sh [image] [jdk] [rounds] [cpus] [csvdir]: load LDBC SF1 persons + KNOWS with Hop3Filtered's own loader, then time
# the filtered three-hop read every way on a copy, with the image's jars. csvdir = the dynamic/ folder of the official
# social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter dataset. ids-sf1.txt = the 500 starts the benchmark samples.
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; ROUNDS=${3:-6}; CPUS=${4:-0-3}
CSV=${5:-$HOME/bench-data/ldbc-sf1-full/social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter/dynamic}
cd "$(dirname "$0")"; W=~/build-scratch/hop3; rm -rf lib cls "$W/java-sf1"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK cpus $CPUS"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 8g -e HOME=/w -v $PWD:/w -v $W:/db -v $CSV:/csv:ro -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls Hop3Filtered.java 2>&1 | grep -v '^Note' || true
ls cls/Hop3Filtered.class >/dev/null
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
JAVA="java -Xms4g -Xmx4g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp /w/lib/*:/w/cls"
FILTER='WARNI|INFO|^WARNING|Truffle|polyglot|JVMCI|graalvm|--log|Configure logging|^\[To|^\* |guest application|WarnInterpreterOnly'
$RUN $JAVA Hop3Filtered load /csv /db/java-sf1 2>&1 | grep -oE "LOADED.*|[A-Za-z.]*Exception.*"
$RUN $JAVA Hop3Filtered /db/java-sf1 /w/ids-sf1.txt "$ROUNDS" 2>&1 | grep -vE "$FILTER"
rm -rf lib cls "$W/java-sf1"

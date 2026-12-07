#!/usr/bin/env bash
# run.sh [image] [jdk] [cpus]: CloseCost on disk (a bind mount under ~/build-scratch) and on tmpfs, same container.
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-0-3}
cd "$(dirname "$0")"; W=~/build-scratch/close-per-index; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK cpus $CPUS"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 6g -e HOME=/w -v $PWD:/w -v $W:/disk --tmpfs /ram:rw,size=3g,uid=$(id -u) -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls CloseCost.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
for d in /disk /ram; do
  $RUN java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' CloseCost $d ${NS:-0,10,30,100} ${MODE:-} 2>&1 | grep -oE 'engine .*|RESULT.*|[A-Za-z.]*Exception.*'
done
rm -rf lib cls "$W"

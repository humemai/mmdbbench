#!/usr/bin/env bash
# run.sh <nDocs> <csr file under ~/bench-data/bigann> <gt file> [jdk] [heap] [rounds] [jfrSeconds] [cpus]
# SPARSE_META=', "rescoreOversample": 0' appends index metadata keys (unset: the engine's defaults)
set -e
N=$1; CSR=$2; GT=$3; JDK=${4:-25}; HEAP=${5:-4g}; ROUNDS=${6:-6}; JFR=${7:-0}; CPUS=${8:-0-3}
IMG=${IMG:-arcadedata/arcadedb:26.10.1-SNAPSHOT}
cd "$(dirname "$0")"; W=~/build-scratch/sparse-layers; rm -rf lib cls "$W"; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK heap $HEAP cpus $CPUS n $N"
RUN="docker run --rm -e SPARSE_META --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 24g -e HOME=/w -v $PWD:/w -v $W:/db -v $HOME/bench-data/bigann:/data:ro -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls SparseLayers.java 2>&1 | grep -v '^Note' || true
ls cls/SparseLayers.class >/dev/null
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xms$HEAP -Xmx$HEAP $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
  -cp "/w/lib/*:/w/cls" SparseLayers /data/$CSR /data/queries.dev.csr /data/$GT "$N" /db/sp "$ROUNDS" "$JFR" 2>&1 \
  | grep -oE 'engine .*|RESULT.*|JFR .*|[A-Za-z.]*Exception.*'
rm -rf lib cls "$W"

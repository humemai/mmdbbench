#!/usr/bin/env bash
docker() { if [ "$1" = run ]; then shift; command docker run --name "sweep-8910-$$-$RANDOM" "$@"; elif [ "$1" = create ]; then shift; command docker create --name "sweep-8910-cp-$$-$RANDOM" "$@"; else command docker "$@"; fi; }
# run.sh [image] [jdk] [cpus]: LiteralCacheChurn on disk (~/build-scratch). ENGINE_JAR=path swaps in an engine jar built
# elsewhere (the buildNumber line names it).
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-4-15}
SRCD="$(dirname "$0")"; rm -rf ~/hunt-work/sweep-8910/work/r-run-literal-params; mkdir -p ~/hunt-work/sweep-8910/work/r-run-literal-params; cp "$SRCD"/* ~/hunt-work/sweep-8910/work/r-run-literal-params/; cd ~/hunt-work/sweep-8910/work/r-run-literal-params; W=~/hunt-work/sweep-8910/work/literal-churn; rm -rf ~/hunt-work/sweep-8910/work/r-run-literal-params/lib ~/hunt-work/sweep-8910/work/r-run-literal-params/cls ~/hunt-work/sweep-8910/work/literal-churn; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK cpus $CPUS"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 4g --memory-swap 4g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls LiteralCacheChurn.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' LiteralCacheChurn /disk/db 2>&1 | grep -E '^RESULT|Exception'
rm -rf ~/hunt-work/sweep-8910/work/r-run-literal-params/lib ~/hunt-work/sweep-8910/work/r-run-literal-params/cls ~/hunt-work/sweep-8910/work/literal-churn

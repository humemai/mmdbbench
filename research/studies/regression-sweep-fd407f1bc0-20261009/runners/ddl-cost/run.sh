#!/usr/bin/env bash
docker() { if [ "$1" = run ]; then shift; command docker run --name "sweep-fd40-$$-$RANDOM" "$@"; elif [ "$1" = create ]; then shift; command docker create --name "sweep-fd40-cp-$$-$RANDOM" "$@"; else command docker "$@"; fi; }
# run.sh [image] [jdk] [cpus]: DdlCost on disk (a bind mount under ~/build-scratch) and on tmpfs, same container.
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-0-3}
SRCD="$(dirname "$0")"; rm -rf ~/hunt-work/sweep-fd40/work/r-run-ddl-cost; mkdir -p ~/hunt-work/sweep-fd40/work/r-run-ddl-cost; cp "$SRCD"/* ~/hunt-work/sweep-fd40/work/r-run-ddl-cost/; cd ~/hunt-work/sweep-fd40/work/r-run-ddl-cost; W=~/hunt-work/sweep-fd40/work/ddl-cost; rm -rf ~/hunt-work/sweep-fd40/work/r-run-ddl-cost/lib ~/hunt-work/sweep-fd40/work/r-run-ddl-cost/cls ~/hunt-work/sweep-fd40/work/ddl-cost; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
echo "image $IMG $(unzip -p lib/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) jdk $JDK cpus $CPUS"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 4g --memory-swap 4g -e HOME=/w -v $PWD:/w -v $W:/disk --tmpfs /ram:rw,size=3g,uid=$(id -u) -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls DdlCost.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
for d in /disk /ram; do
  $RUN java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' DdlCost $d ${ROUNDS:-30} 2>&1 | grep -oE 'engine .*|RESULT.*|[A-Za-z.]*Exception.*'
done
rm -rf ~/hunt-work/sweep-fd40/work/r-run-ddl-cost/lib ~/hunt-work/sweep-fd40/work/r-run-ddl-cost/cls ~/hunt-work/sweep-fd40/work/ddl-cost

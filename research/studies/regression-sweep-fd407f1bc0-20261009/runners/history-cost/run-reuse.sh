#!/usr/bin/env bash
docker() { if [ "$1" = run ]; then shift; command docker run --name "sweep-fd40-$$-$RANDOM" "$@"; elif [ "$1" = create ]; then shift; command docker create --name "sweep-fd40-cp-$$-$RANDOM" "$@"; else command docker "$@"; fi; }
# run-reuse.sh [image] [jdk] [cpus]: BucketSpaceReuse (the upstream repro) on disk (~/build-scratch).
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-4-15}
SRCD="$(dirname "$0")"; rm -rf ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost; mkdir -p ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost; cp "$SRCD"/* ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost/; cd ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost; W=~/hunt-work/sweep-fd40/work/space-reuse; rm -rf ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost/lib ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost/cls ~/hunt-work/sweep-fd40/work/space-reuse; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 4g --memory-swap 4g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls BucketSpaceReuse.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx2g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' BucketSpaceReuse /disk/db 2>&1 \
  | grep -E '^(engine|[0-9,]+ documents|after deleting|chunk)'
rm -rf ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost/lib ~/hunt-work/sweep-fd40/work/r-run-reuse-history-cost/cls ~/hunt-work/sweep-fd40/work/space-reuse

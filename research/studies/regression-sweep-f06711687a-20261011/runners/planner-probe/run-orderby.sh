#!/usr/bin/env bash
docker() { if [ "$1" = run ]; then shift; command docker run --name "sweep-f067-$$-$RANDOM" "$@"; elif [ "$1" = create ]; then shift; command docker create --name "sweep-f067-cp-$$-$RANDOM" "$@"; else command docker "$@"; fi; }
# run.sh [image] [jdk] [cpus]: OrderByLimit (index-answerable queries vs full scan) on disk (~/build-scratch).
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; JDK=${2:-25}; CPUS=${3:-4-15}
SRCD="$(dirname "$0")"; rm -rf ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe; mkdir -p ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe; cp "$SRCD"/* ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe/; cd ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe; W=~/hunt-work/sweep-f067/work/orderby-limit; rm -rf ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe/lib ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe/cls ~/hunt-work/sweep-f067/work/orderby-limit; mkdir -p lib cls "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." lib/ >/dev/null; docker rm -v "$cid" >/dev/null
[ -n "$ENGINE_JAR" ] && { rm -f lib/arcadedb-engine-*.jar lib/arcadedb-ha-raft-*-shaded.jar; cp "$ENGINE_JAR" lib/; }
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus $CPUS -m 4g --memory-swap 4g -e HOME=/w -v $PWD:/w -v $W:/disk -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/w/lib/*' -d /w/cls OrderByLimit.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx3g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/lib/*:/w/cls' OrderByLimit /disk/db ${N:-1000000} 2>&1 \
  | grep '^RESULT'
rm -rf ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe/lib ~/hunt-work/sweep-f067/work/r-run-orderby-planner-probe/cls ~/hunt-work/sweep-f067/work/orderby-limit

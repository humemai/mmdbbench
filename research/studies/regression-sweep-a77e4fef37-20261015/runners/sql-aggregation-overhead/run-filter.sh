#!/usr/bin/env bash
docker() { if [ "$1" = run ]; then shift; command docker run --name "sweep-af98-$$-$RANDOM" "$@"; elif [ "$1" = create ]; then shift; command docker create --name "sweep-af98-cp-$$-$RANDOM" "$@"; else command docker "$@"; fi; }
# run-filter.sh [image] [rows] [reps] [cpus]: ParallelFilterProbe at 1 and 4 buckets, Temurin 25 + compact headers and 21.
set -e
IMG=${1:-arcadedata/arcadedb:26.10.1-SNAPSHOT}; ROWS=${2:-2000000}; REPS=${3:-7}; CPUS=${4:-0-3}
SRCD="$(dirname "$0")"; rm -rf ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead; mkdir -p ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead; cp "$SRCD"/* ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead/; cd ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead; W=~/hunt-work/sweep-af98/work/aggfilter; rm -rf ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead/libf ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead/clsf ~/hunt-work/sweep-af98/work/aggfilter; mkdir -p libf clsf "$W"
cid=$(docker create "$IMG"); docker cp "$cid:/home/arcadedb/lib/." libf/ >/dev/null; docker rm -v "$cid" >/dev/null
echo "image $IMG $(unzip -p libf/arcadedb-engine-*.jar com/arcadedb/arcadedb.properties | grep buildNumber) cpus $CPUS"
COMMON="-Xms3g -Xmx3g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED"
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 4g --memory-swap 4g -e HOME=/w -v "$PWD":/w -w /w eclipse-temurin:21-jdk javac -nowarn -cp '/w/libf/*' -d /w/clsf TpchAggProfile.java ParallelFilterProbe.java 2>&1 | grep -v '^Note' || true
ls clsf/ParallelFilterProbe.class >/dev/null
for jdk in "25 -XX:+UseCompactObjectHeaders" "21"; do
  set -- $jdk
  for b in 1 4; do
    echo "=== jdk $1 ${2:-} buckets $b"
    docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 4g --memory-swap 4g -e HOME=/w -v "$PWD":/w -v "$W":/db -w /w eclipse-temurin:$1-jdk \
      java $COMMON ${2:-} -cp "/w/libf/*:/w/clsf" ParallelFilterProbe /db/agg "$ROWS" "$b" "$REPS" 2>&1 \
      | grep -oE 'RESULT.*|buckets [0-9]+, cores.*|^\s+\+ .*|[A-Za-z.]*Exception.*'
  done
done
rm -rf ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead/libf ~/hunt-work/sweep-af98/work/r-run-filter-sql-aggregation-overhead/clsf ~/hunt-work/sweep-af98/work/aggfilter

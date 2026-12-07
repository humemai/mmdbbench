#!/usr/bin/env bash
# run.sh JARS_DIR JDK TAG [ROUNDS] [SAMPLE_EVERY]: LsmChurnGrowth on JDK 21 or 25 (docker eclipse-temurin:JDK-jdk, cores 4,5, -m 2g, -Xmx1g), defaults 3000 rounds, sample every 100.
# Output out/TAG.log (all) and out/TAG.txt (SAMPLE/FILE/OTHER/RESULT lines). Exit 1 when no RESULT line. MEASURE 0: sizes are the claim, ms_last is info only.
set -u
CLS=${CLS:-LsmChurnGrowth}; JOPTS=${JOPTS:-}   # JOPTS: extra JVM options, e.g. -Darcadedb.indexCompactionFullSeriesThreshold=3
#   # CLS=LsmChurnSeries adds a SERIES line per Doc index (series count, mutable pages)
J=$1; K=$2; T=$3; R=${4:-3000}; S=${5:-100}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
docker run --rm --cpuset-cpus 4,5 -m 2g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${K}-jdk" bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/${CLS}.java && java -Xmx1g ${JOPTS:-} --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' ${CLS} $R $S /tmp/db" > "$O/$T.log" 2>&1
grep -aoE "(SAMPLE|FILE|OTHER|SERIES|RESULT) .*" "$O/$T.log" > "$O/$T.txt"
grep -aq "^RESULT " "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }

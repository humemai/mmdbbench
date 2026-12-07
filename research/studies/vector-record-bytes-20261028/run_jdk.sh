#!/usr/bin/env bash
# run_jdk.sh JARS_DIR JDK TAG [N] [DIM]: RecordBytes on JDK 21 or 25 (docker eclipse-temurin:JDK-jdk, cores 4,5, -m 3g, -Xmx2g), default 20000 rows x 1536. NEW copy of run.sh (JDK 25 only, untouched) with the JDK argument as in ../vector-stale-index-20261029/run.sh.
# Output out/TAG.log and out/TAG.txt (INFO one document / RESULT). Untimed (bytes). MEASURE 1 by the queue convention. Exit 1 when no RESULT java= line.
set -u
J=$1; K=$2; T=$3; N=${4:-20000}; DIM=${5:-1536}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${K}-jdk" bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/RecordBytes.java && java -Xmx2g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' RecordBytes /tmp/db $N $DIM" > "$O/$T.log" 2>&1
grep -aoE '(INFO one document|RESULT).*' "$O/$T.log" > "$O/$T.txt"
grep -aq 'RESULT java=' "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }
cat "$O/$T.txt"

#!/usr/bin/env bash
# run.sh JARS_DIR TAG [N] [DIM]: RecordBytes on JDK 25 (docker, cores 4,5, -m 3g, -Xmx2g), default 20000 rows x 1536. Output out/TAG.txt. Untimed (bytes). MEASURE 1.
set -u
J=$1; T=$2; N=${3:-20000}; DIM=${4:-1536}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/RecordBytes.java && java -Xmx2g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' RecordBytes /tmp/db $N $DIM" > "$O/$T.log" 2>&1
grep -aoE '(INFO one document|RESULT).*' "$O/$T.log" > "$O/$T.txt"
grep -aq 'RESULT java=' "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }

#!/usr/bin/env bash
# run.sh JARS_DIR JDK TAG: Verify10894 on JDK 21 or 25 (docker eclipse-temurin:JDK-jdk, cores 4,5, -m 2g, -Xmx1g). Output out/TAG.log (raw) and out/TAG.txt (INFO/CHECK/RESULT lines). Exit 1 when there is no RESULT line. MEASURE 0 (correctness only, no timings).
set -u
J=$1; K=$2; T=$3; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
docker run --rm --cpuset-cpus 4,5 -m 2g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${K}-jdk" bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Verify10894.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' Verify10894 /tmp/db" > "$O/$T.log" 2>&1
grep -aoE "(INFO|CHECK|RESULT) .*" "$O/$T.log" | grep -avE "^INFO +\[" > "$O/$T.txt"
grep -aq "RESULT fails=" "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }

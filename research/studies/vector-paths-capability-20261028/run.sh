#!/usr/bin/env bash
# run.sh JARS_DIR TAG [N]: Capability on JDK 25 (docker, cores 4,5, -m 2g, -Xmx1g), default N=5000. Output out/TAG.txt (INFO/CHECK/RESULT). Exit 0 when the RESULT line is present. MEASURE 1.
set -u
J=$1; T=$2; N=${3:-5000}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"
docker run --rm --cpuset-cpus 4,5 -m 2g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Capability.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' Capability /tmp/db $N" > "$O/$T.log" 2>&1
grep -aoE "(INFO|CHECK|RESULT) .*" "$O/$T.log" | grep -avE "^INFO +\[" > "$O/$T.txt"
grep -aq "RESULT fails=" "$O/$T.log" || { echo "empty run"; tail -n 20 "$O/$T.log"; exit 1; }

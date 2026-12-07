#!/usr/bin/env bash
# run.sh JARS_DIR TAG: ScalarArrayFloats on JDK 21 and 25 (docker eclipse-temurin, cores 4,5, -m 2g). Output out/TAG.txt (RESULT lines + SEVERE log lines). Exit 1 without RESULT.
set -u
J=$1; T=$2; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; : > "$O/$T.txt"; rc=0
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 2g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${v}-jdk" bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/ScalarArrayFloats.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' ScalarArrayFloats /tmp/db" > "$O/$T-jdk$v.log" 2>&1
  { echo "--- JDK $v"; grep -aE 'RESULT|SEVERE|WARNING.*embedding|Exception' "$O/$T-jdk$v.log" | cut -c1-300; } >> "$O/$T.txt"
  grep -aq '^RESULT java=' "$O/$T-jdk$v.log" || { echo "empty run on JDK $v"; tail -n 15 "$O/$T-jdk$v.log"; rc=1; }
done
exit $rc

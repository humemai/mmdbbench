#!/usr/bin/env bash
# run.sh JARS_DIR: compile RidOnlyPageCache (the upstream issue's repro) and run its steps on JDK 21 and 25 in docker (cores 14,15): build INT8, then
# `query api` and `query sql-rid`, each in a fresh JVM, as the source header says; output run-jdkNN.log. Exit 1 on any compile or step failure.
set -u
J=$1; H=$(cd "$(dirname "$0")" && pwd); rc=0
for v in 21 25; do
  docker run --rm --cpuset-cpus 14,15 -m 6g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${v}-jdk" bash -c "set -e
    mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/RidOnlyPageCache.java
    R='java -Xmx3g --add-modules jdk.incubator.vector -cp /jars/*:/tmp/c RidOnlyPageCache'
    \$R build /tmp/ridonly INT8
    \$R query /tmp/ridonly api
    \$R query /tmp/ridonly sql-rid" > "$H/run-jdk$v.log" 2>&1 || { echo "jdk$v failed"; tail -n 20 "$H/run-jdk$v.log"; rc=1; }
done
exit $rc

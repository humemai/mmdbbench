#!/usr/bin/env bash
# run.sh JARS_DIR LABEL: compile Verify10707 against the engine library (it includes the server jar) and run it on JDK 21 and JDK 25 (docker, cores 4,5, -m 3g); one log per JDK in out/LABEL-jdkN.log. Untimed. Exit 1 on any FAIL or build error. MEASURE 1: alone.
set -u
J=$1; L=$2; H=$(cd "$(dirname "$0")" && pwd); rc=0
mkdir -p "$H/out"
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w" -w /w eclipse-temurin:$v-jdk bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c Verify10707.java && java -cp '/jars/*:/tmp/c' Verify10707 /tmp/db10707" > "$H/out/$L-jdk$v.log" 2>&1 || rc=1
  echo "== $L jdk$v"; grep -E '^(CHECK|RESULT|==)' "$H/out/$L-jdk$v.log"
done
exit $rc

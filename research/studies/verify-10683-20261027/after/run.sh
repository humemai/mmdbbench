#!/usr/bin/env bash
# run.sh JARS_DIR: compile Verify10683 against the engine library and run it on JDK 21 and JDK 25 (docker, cores 4,5); one log per JDK. Untimed.
set -u
J=$1; H=$(cd "$(dirname "$0")" && pwd); rc=0
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w" -w /w eclipse-temurin:$v-jdk bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c Verify10683.java && java -cp '/jars/*:/tmp/c' Verify10683 /tmp/db10683" > "$H/jdk$v.log" 2>&1 || rc=1
  grep -E '^(CHECK|RESULT)' "$H/jdk$v.log"
done
exit $rc

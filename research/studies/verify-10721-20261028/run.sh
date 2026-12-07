#!/usr/bin/env bash
# run.sh JARS_DIR OUTDIR: compile Verify10721 against the engine library and run it on JDK 21 and JDK 25 (docker, cores 4,5); one log per JDK in OUTDIR. Untimed.
set -u
J=$1; O=$2; H=$(cd "$(dirname "$0")" && pwd); rc=0
mkdir -p "$O"
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -w /w eclipse-temurin:$v-jdk bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c Verify10721.java && java -cp '/jars/*:/tmp/c' Verify10721 /tmp/db10721" > "$O/jdk$v.log" 2>&1 || rc=1
  echo "=== jdk $v"; grep -E '^(INFO|CHECK|RESULT)' "$O/jdk$v.log"
done
exit $rc

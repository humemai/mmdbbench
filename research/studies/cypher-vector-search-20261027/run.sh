#!/usr/bin/env bash
# run.sh JARS_DIR: compile CypherVectorProbe against the engine library and run it on JDK 25 (docker, cores 4,5); untimed. Log: jdk25.log
set -u
J=$1; H=$(cd "$(dirname "$0")" && pwd)
docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w" -w /w eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c CypherVectorProbe.java && java -cp '/jars/*:/tmp/c' CypherVectorProbe /tmp/dbprobe" > "$H/jdk25.log" 2>&1; rc=$?
grep -E '^(CHECK|INFO|RESULT)' "$H/jdk25.log"; exit $rc

#!/usr/bin/env bash
# run.sh JARS_DIR [N] [DIM] [FRAC]: DelDuringRebuild on JDK 25 (docker, cores 4,5, 4 GB, -Xmx3g). Untimed. Log: run.log
set -u
J=$1; N=${2:-100000}; DIM=${3:-128}; FRAC=${4:-0.25}; H=$(cd "$(dirname "$0")" && pwd)
docker run --rm --cpuset-cpus 4,5 -m 4g -v "$J:/jars:ro" -v "$H:/w" -w /w eclipse-temurin:25-jdk bash -c \
  "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c DelDuringRebuild.java && java -Xmx3g -cp '/jars/*:/tmp/c' DelDuringRebuild /tmp/dbdel $N $DIM $FRAC" > "$H/run.log" 2>&1; rc=$?
tr '\r' '\n' < "$H/run.log" | grep -oE '(CHECK|INFO|RESULT) .*' | cut -c1-400; exit $rc

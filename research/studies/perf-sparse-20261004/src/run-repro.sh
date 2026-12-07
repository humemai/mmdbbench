#!/usr/bin/env bash
# run-repro.sh <jar dir> <jdk: 25 or 21> <data dir> [rounds] [jfr output file]
# <data dir> holds the public BigANN sparse track files: base_small.csr, queries.dev.csr, base_small.dev.gt
# (gs://ann-challenge-sparse-vectors/csr/). <jar dir> is an ArcadeDB lib directory (engine jar and dependencies).
# Two cores, 4 GB container, 2 GB heap; JDK 25 runs with compact object headers.
set -e
LIB=$(readlink -f "$1"); JDK=$2; DATA=$(readlink -f "$3"); ROUNDS=${4:-6}; JFR=${5:-}
HERE=$(dirname "$(readlink -f "$0")")
W=$(mktemp -d "${SCRATCH:-$HOME}/sparse-repro-XXXXXX"); mkdir -p "$W/cls" "$W/db"; cp "$HERE/SparseScorerCost.java" "$W/"
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus ${CPUS:-4-5} -m ${MEM:-4g} --memory-swap ${MEM:-4g} -v $W:/w -v $LIB:/alib:ro -v $DATA:/data:ro -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/alib/*' -d /w/cls SparseScorerCost.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xms2g -Xmx2g $EXTRA -XX:FlightRecorderOptions:stackdepth=64 --add-modules=jdk.incubator.vector \
  -cp '/alib/*:/w/cls' SparseScorerCost /data/base_small.csr /data/queries.dev.csr /data/base_small.dev.gt /w/db/sp "$ROUNDS" \
  ${JFR:+/w/serial.jfr}
[ -n "$JFR" ] && cp "$W/serial.jfr" "$JFR"
rm -rf "$W"

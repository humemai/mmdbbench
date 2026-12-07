#!/usr/bin/env bash
# run.sh <lib> <rows> <reps> <maxPageRAM MB>: one container, cores 12-15, 4 GiB cap, heap 2560m, Temurin 25.
set -euo pipefail
LIB=$1; ROWS=$2; REPS=$3; CACHE=$4
HERE=$(cd "$(dirname "$0")" && pwd)
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g -e HOME=/w \
  -v "$HOME/build-scratch/hunt-schema/$LIB:/lib-arcade:ro" -v "$HERE:/w" -w /w eclipse-temurin:25-jdk bash -c "
    set -e
    [ -f /w/cls/ShipdateIndexScale.class ] || javac -d /w/cls -cp '/lib-arcade/*' /w/src/ShipdateIndexScale.java
    java -Xms2560m -Xmx2560m -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
      -Darcadedb.maxPageRAM=$CACHE -cp '/lib-arcade/*:/w/cls' ShipdateIndexScale /w/data/db $ROWS $REPS 2>&1 \
      | grep -oE 'RESULT.*|answers identical.*|[0-9.]+-SNAPSHOT.*rows loaded.*|[A-Za-z]+Exception.*|Setting .*maxPageRAM.*'
  "

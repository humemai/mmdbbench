#!/usr/bin/env bash
# compile.sh LIB(oct|98a1|path) JDK: javac LsqbQ9.java against the lib, on the build cores 12-15.
set -euo pipefail
L=$1; JDK=$2
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-lsqb-q9-20261004
W=$HOME/hunt-work/lsqb-20261004
case $L in oct|98a1|ce10|2691) LD=$HOME/build-scratch/hunt-schema/lib-$L ;; *) LD=$L ;; esac
CLS=$W/cls-$(basename "$LD")-$JDK; rm -rf "$CLS"; mkdir -p "$CLS"
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -v "$N:/src:ro" -v "$LD:/alib:ro" -v "$CLS:/cls" \
  eclipse-temurin:$JDK-jdk javac -nowarn -cp '/alib/*' -d /cls /src/LsqbQ9.java 2>&1 | grep -v '^Note' || true
ls "$CLS"

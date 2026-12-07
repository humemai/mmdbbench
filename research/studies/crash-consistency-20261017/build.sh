#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# build.sh [SRC.java...]: compile src/*.java into cls/ with --release 21 (runs on JDK 21 and 25), cores 10-11.
S=$(cd "$(dirname "$0")" && pwd); L=${LIB:-$HOME/build-scratch/jars-8bebc13f6b/arcadedb-lib}
mkdir -p "$S/${OUT:-cls}"
nice -n 10 taskset -c 10-11 docker run --rm --cpuset-cpus 10-11 -m 5g --user "$(id -u):$(id -g)" -e HOME=/w -v "$S:/w" -v "$L:/alib:ro" -w /w eclipse-temurin:21-jdk javac --release 21 -nowarn -cp '/alib/*' -d ${OUT:-cls} "${@:-src/Crash.java}"

#!/usr/bin/env bash
# buildpatch.sh NAME FILE...: compile the given engine source files (paths relative to the engine worktree ~/build-scratch/src-af98/engine/src/main/java)
# against the af98f36528 jars into ~/build-scratch/perf-hot-20261013/patch-NAME (classes only, put FIRST on the classpath by run.sh PATCH=). JDK 25 javac --release 21.
set -eu; N=$1; shift
S=${SRC:-$HOME/build-scratch/src-af98}/engine/src/main/java; O=$HOME/build-scratch/perf-hot-20261013/patch-$N; rm -rf "$O"; mkdir -p "$O"
LIB=$HOME/build-scratch/jars-af98f36528/arcadedb-lib
docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 10-11 -m 2g -v "$S:/src:ro" -v "$LIB:/alib:ro" -v "$O:/out" eclipse-temurin:25-jdk \
  javac -nowarn --release 21 -proc:none -cp "/alib/*" -d /out $(for f in "$@"; do echo /src/$f; done)
find "$O" -name '*.class' | wc -l

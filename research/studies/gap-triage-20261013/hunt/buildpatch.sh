#!/usr/bin/env bash
# REMOVE WHEN: the gap-triage-20261013 findings are filed or closed.
# buildpatch.sh NAME FILE...: compile engine source files (paths relative to engine/src/main/java of the worktree ~/build-scratch/src-gap, af98f36528 + edits)
# against the af98f36528 jars into ~/build-scratch/gap-triage-20261013/patch-NAME (classes only; run.sh PATCH= puts them FIRST on the classpath). JDK 25 javac --release 21.
set -eu; N=$1; shift
S=$HOME/build-scratch/src-gap/engine/src/main/java; O=$HOME/build-scratch/gap-triage-20261013/patch-$N; rm -rf "$O"; mkdir -p "$O"
LIB=$HOME/build-scratch/jars-af98f36528/arcadedb-lib
nice -n 19 docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 10-11 -m 2g -v "$S:/src:ro" -v "$LIB:/alib:ro" -v "$O:/out" eclipse-temurin:25-jdk \
  javac -nowarn --release 21 -proc:none -cp "/alib/*" -d /out $(for f in "$@"; do echo /src/$f; done)
find "$O" -name '*.class' | wc -l

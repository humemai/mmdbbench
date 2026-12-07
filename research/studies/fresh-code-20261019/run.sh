#!/bin/bash
# REMOVE WHEN: the fresh-code-20261019 schema probe is superseded
# usage: run.sh <SHA> <prog.java> <args...>
SHA=$1; P=$2; shift 2
W=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/fresh-0419-$SHA-$$; mkdir -p $S
docker run --rm --cpuset-cpus 4-7 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$SHA/arcadedb-lib:/alib:ro -v $W:/src:ro -v $S:/db eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/$P /db/d "$@" 2>&1
rm -rf $S

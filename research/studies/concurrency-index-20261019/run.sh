#!/bin/bash
# REMOVE WHEN: the index-invariant findings are filed or dropped (or 2026-11-15).
# usage: run.sh <N|R> <kind> [from to threads commits keys]
W=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/concurrency-index-20261019
case $1 in N) J=14ce29fb67;; R) J=e5040d0339;; esac
S=$HOME/build-scratch/cix-0419-$1-$2; rm -rf $S; mkdir -p $S
docker run --rm --cpuset-cpus 8-11 -m 4g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$J/arcadedb-lib:/alib:ro -v $W:/src:ro -v $S:/db eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/IndexInvariant2.java /db ${2} ${3:-1} ${4:-30} ${5:-3} ${6:-40} ${7:-8} > $W/out/$1-$2.raw 2>&1
grep -aoE "(RESULT|DONE|IDX|  \[).*" $W/out/$1-$2.raw > $W/out/$1-$2.txt
rm -rf $S

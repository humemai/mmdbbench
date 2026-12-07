#!/bin/bash
# REMOVE WHEN: the newEdges wrong-answer probe (2026-10-19) is reported upstream or dropped (by 2026-11-30)
# usage: run.sh <sha10> <outfile>   (laptop only, cpuset 8-11, 4g)
SHA=$1; OUT=$2; W=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/new-edges-20261019
: > "$OUT"
run() { # kind props biarg seed
  S=$HOME/build-scratch/ne-0419-$SHA-$1-$2-$3-$4; rm -rf "$S"; mkdir -p "$S"
  timeout 600 docker run --rm --cpuset-cpus 8-11 -m 4g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp \
    -v $HOME/build-scratch/jars-$SHA/arcadedb-lib:/alib:ro -v $W:/src:ro -v "$S":/db eclipse-temurin:25-jdk \
    java -Xmx2g -XX:+UseCompactObjectHeaders -cp '/alib/*' /src/NewEdges.java /db/d $4 $1 $2 $3 2>&1 | grep -ao "RESULT .*\|Exception.*\|Caused by.*" | head -150 >> "$OUT"
  rm -rf "$S"
}
for seed in 1 2 3 4 5 6 7 8 9 10; do
  for props in 0 1; do
    run bi $props true $seed
    run bi $props false $seed
    run uni $props true $seed
    run uni $props false $seed
    run light $props true $seed
  done
  run mix 1 true $seed
done
echo DONE >> "$OUT"

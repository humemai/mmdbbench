#!/usr/bin/env bash
# run10704.sh JARS_DIR: #10704 verified on a merge build (fixed by #10744): VecDefaultBeam (the PR's harness, copied unchanged) on SIFT 100k, 300 queries,
# untimed, recall@10 of a plain vectorNeighbors at the default beam must equal the explicit beam 100 (0.9973 in the PR; 0.9347 before). JDK 21 and 25, docker, cores 4,5.
set -u
J=$1; H=$(cd "$(dirname "$0")" && pwd)
for v in 21 25; do
  docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w" -v "$HOME/bench-data/dense1m:/data:ro" -w /w eclipse-temurin:$v-jdk bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c VecDefaultBeam.java && java -Xmx2g -cp '/jars/*:/tmp/c' VecDefaultBeam /tmp/db10704 100000 300" > "$H/jdk$v-10704.log" 2>&1
  echo "== JDK $v"; grep -E '^RESULT' "$H/jdk$v-10704.log"
done

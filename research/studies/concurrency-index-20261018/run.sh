#!/usr/bin/env bash
# REMOVE WHEN: the index-invariant findings are filed or dropped (or 2026-11-15).
# run.sh SHA10 CPUS KIND SEED_FROM SEED_TO THREADS COMMITS_PER_THREAD [KEYS] ; output appended to out/<kind>-<sha>-<threads>t.txt
H=$(cd "$(dirname "$0")" && pwd); S=$1; CPU=$2; K=$3; A=$4; B=$5; T=$6; C=$7; N=${8:-16}
D=$HOME/build-scratch/concurrency-index/$S-$K-$T-$CPU; rm -rf "${D:?}"; mkdir -p "$D" "$H/out"
timeout 3000 docker run --rm --cpuset-cpus "$CPU" -m 5g --memory-swap 5g -w /tmp --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" \
  eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/IndexInvariant.java /db "$K" "$A" "$B" "$T" "$C" "$N" 2>&1 \
  | grep -aoE "(RESULT|DONE) .*|^  .*|[A-Za-z.]*Exception: .*|error: .*" >> "$H/out/$K-$S-${T}t.txt"
rm -rf "${D:?}"

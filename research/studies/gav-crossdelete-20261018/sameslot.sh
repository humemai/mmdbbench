#!/usr/bin/env bash
# REMOVE WHEN: the view's lost-edge finding is filed or dropped. sameslot.sh SHA10 JDK: GavSameSlot, both view modes, cores 8-11, 3 GB.
H=$(cd "$(dirname "$0")" && pwd); S=$1; J=$2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
for M in SYNCHRONOUS ASYNCHRONOUS; do
  D=$HOME/build-scratch/gav-sameslot/$S-$J-$M; rm -rf "${D:?}"; mkdir -p "$D" "$H/out"
  timeout 600 docker run --rm --cpuset-cpus ${ARC_CPUS:-8-11} -m 3g --memory-swap 3g -w /tmp --user "$(id -u):$(id -g)" -e HOME=/tmp -v "$HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro" -v "$H:/src:ro" -v "$D:/db" \
    eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/GavSameSlot.java /db "$M" 2>&1 \
    | grep -aoE "(RESULT|INFO view) .*|[A-Za-z.]*Exception: .*|error: .*"
  rm -rf "${D:?}"
done > "$H/out/sameslot-$S-$J.txt"; cat "$H/out/sameslot-$S-$J.txt"

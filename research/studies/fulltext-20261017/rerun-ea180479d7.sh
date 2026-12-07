#!/usr/bin/env bash
# Copy of run.sh for main ea180479d7 (jars-ea180479d7), plus the Min/Min2 programs. Same seeds/N as the baseline: s1 N=400; s2 s3 s4 N=1200 (JDK25); s2 on JDK21; nodup s3 s5; Min, Min2.
# Outputs out/ea180479d7-j25-s1.txt ..., out/min-ea180479d7-j25.txt, out/min2-ea180479d7-j2{5,1}.txt. Baseline: out/main-j25-s1.txt ...
D=$(cd "$(dirname "$0")" && pwd); J=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib; mkdir -p "$D/out"
ft() { local JDK=$1 TAG=$2 PROG=$3; shift 3; local X=""; [ $JDK = 25 ] && X=-XX:+UseCompactObjectHeaders
  mkdir -p "$D/db-$TAG"
  docker run --rm --name "ftx-$TAG" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g -v "$J":/alib:ro -v "$D":/w -w /w eclipse-temurin:$JDK-jdk \
    java ${JOPT:-} $X -Xmx2g -cp '/alib/*' $PROG.java "$@" /w/db-$TAG > "$D/out/$TAG.txt" 2>&1
  rm -rf "${D:?}/db-$TAG"; echo "$TAG done $(date +%T)"; }
ft 25 ea180479d7-j25-s1 Ft 1 400
for s in 2 3 4; do ft 25 ea180479d7-j25-s$s Ft $s 1200; done
ft 21 ea180479d7-j21-s2 Ft 2 1200
for s in 3 5; do JOPT=-Dnodup=1 ft 25 ea180479d7-j25-nodup-s$s Ft $s 1200; done
ft 25 min-ea180479d7-j25 Min; ft 25 min2-ea180479d7-j25 Min2; ft 21 min2-ea180479d7-j21 Min2

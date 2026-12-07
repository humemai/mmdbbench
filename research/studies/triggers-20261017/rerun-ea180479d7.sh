#!/usr/bin/env bash
# Regression net on main ea180479d7: T (full matrix) and M (minimal cases) on JDK 25 and 21 -> out/T-ea180479d7-<jdk>.txt, out/M-ea180479d7-<jdk>.txt (baseline out/T-main21.txt, out/M-main25.txt, ...).
cd "$(dirname "$0")"; J=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib
for jdk in 25 21; do F=""; [ $jdk = 25 ] && F=-XX:+UseCompactObjectHeaders
  for c in T M; do FLAGS=$F CLS=$c ./run.sh $J eclipse-temurin:$jdk-jdk $c-ea180479d7-$jdk; echo "$c $jdk rc=$?"; done; done

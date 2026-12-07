#!/usr/bin/env bash
# Regression net on main ea180479d7: RoundTrip and Min on JDK 25 and 21 -> out/RoundTrip-ea180479d7-<jdk>.txt, out/Min-ea180479d7-<jdk>.txt (baseline out/RoundTrip-main25.txt ...).
cd "$(dirname "$0")"; J=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib
for jdk in 25 21; do for p in RoundTrip Min; do PROG=$p ./run.sh $J $jdk ea180479d7-$jdk; echo "$p $jdk rc=$?"; done; done

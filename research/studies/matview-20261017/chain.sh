#!/usr/bin/env bash
cd "$(dirname "$0")"; J=~/build-scratch/jars-a759246daa/arcadedb-lib
for s in 2 3 4; do NOSUB=1 ./run.sh $J eclipse-temurin:25-jdk main25nosub INCREMENTAL $s 200; done
for s in 2 3; do NOSUB=1 ./run.sh $J eclipse-temurin:25-jdk main25nosub MANUAL $s 200; NOSUB=1 ./run.sh $J eclipse-temurin:25-jdk main25nosub PERIODIC $s 120; done
echo finished > out/chain.done

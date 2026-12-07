#!/usr/bin/env bash
# Regression net on main ea180479d7, same seeds/steps as the baseline (chain.sh + seed-1 runs): outputs out/ea25-*, ea25nosub-*, ea21-*, min-ea25-*, min-ea21-* (baseline main25-*, main25nosub-*, main21-*, min-main25.txt ...).
cd "$(dirname "$0")"; J=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib; I25=eclipse-temurin:25-jdk; I21=eclipse-temurin:21-jdk
./run.sh $J $I25 ea25 INCREMENTAL 1 200; ./run.sh $J $I25 ea25 MANUAL 1 200; ./run.sh $J $I25 ea25 PERIODIC 1 120
for s in 2 3 4; do NOSUB=1 ./run.sh $J $I25 ea25nosub INCREMENTAL $s 200; done
for s in 2 3; do NOSUB=1 ./run.sh $J $I25 ea25nosub MANUAL $s 200; NOSUB=1 ./run.sh $J $I25 ea25nosub PERIODIC $s 120; done
./run.sh $J $I21 ea21 INCREMENTAL 1 200
PROG=MvMin ./run.sh $J $I25 min-ea25 INCREMENTAL 1 1; PROG=MvMin ./run.sh $J $I21 min-ea21 INCREMENTAL 1 1
echo matview-done

#!/usr/bin/env bash
# #8775's repro (TxScan, now with a written and a REPEATABLE_READ transaction) on the build #8775 was filed on
# (8a3cec6094, the #8771 merge) and on PR #8779's head (b8022f9443), both JDKs, interleaved.
cd "$(dirname "$0")"
for j in 25 21; do
  ENGINE_JAR=$HOME/build-scratch/engine-8a3cec6094.jar ./run-tx.sh arcadedb-snap:cb43e1e062 $j > verify-tx-8a3cec6094-jdk$j.txt 2>&1
  ENGINE_JAR=$HOME/build-scratch/engine-pr8779-b8022f9443.jar ./run-tx.sh arcadedb-snap:cb43e1e062 $j > verify-tx-pr8779-b8022f9443-jdk$j.txt 2>&1
done
echo done

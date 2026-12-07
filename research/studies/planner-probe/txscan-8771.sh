#!/usr/bin/env bash
# After verify-8771.sh: TxScan on the filed build and the #8771 build, both JDKs.
cd "$(dirname "$0")"
end=$(( $(date +%s) + 10800 ))
until grep -q "^done" verify-8771.log 2>/dev/null; do [ $(date +%s) -gt $end ] && { echo deadline > txscan-8771.done; exit 1; }; sleep 30; done
J=$HOME/build-scratch/engine-8a3cec6094.jar
for j in 25 21; do
  ./run-tx.sh arcadedb-snap:2fa02b3dde $j > txscan-2fa02b3dde-jdk$j.txt 2>&1
  ENGINE_JAR=$J ./run-tx.sh arcadedb-snap:cb43e1e062 $j > txscan-8a3cec6094-jdk$j.txt 2>&1
done
echo done > txscan-8771.done

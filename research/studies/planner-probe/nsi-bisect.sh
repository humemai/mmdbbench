#!/usr/bin/env bash
# After txscan-8771.sh: SQL ascending on the NULL_STRATEGY INDEX type across builds, JDK 25, twice each (interleaved).
cd "$(dirname "$0")"
end=$(( $(date +%s) + 10800 ))
until [ -f txscan-8771.done ]; do [ $(date +%s) -gt $end ] && { echo deadline > nsi-bisect.done; exit 1; }; sleep 30; done
J=$HOME/build-scratch/engine-8a3cec6094.jar
for round in 1 2; do
  for b in 2fa02b3dde e02e86f938 cb43e1e062; do ./run-nsi.sh arcadedb-snap:$b 25 >> nsi-$b-jdk25.txt 2>&1; done
  ENGINE_JAR=$J ./run-nsi.sh arcadedb-snap:cb43e1e062 25 >> nsi-8a3cec6094-jdk25.txt 2>&1
done
echo done > nsi-bisect.done

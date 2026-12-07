#!/usr/bin/env bash
# #8723/#8724/#8725 repros on the filed build (2fa02b3dde) and on the engine built at #8771's merge (8a3cec6094,
# in the cb43e1e062 snapshot's lib), both JDKs, builds interleaved. Answers are checked inside the programs.
cd "$(dirname "$0")"
J=$HOME/build-scratch/engine-8a3cec6094.jar
for j in 25 21; do
  ./run-cod.sh arcadedb-snap:2fa02b3dde $j > verify-cod-2fa02b3dde-jdk$j.txt 2>&1
  ENGINE_JAR=$J ./run-cod.sh arcadedb-snap:cb43e1e062 $j > verify-cod-8a3cec6094-jdk$j.txt 2>&1
  ./run-mand.sh arcadedb-snap:2fa02b3dde $j > verify-mand-2fa02b3dde-jdk$j.txt 2>&1
  ENGINE_JAR=$J ./run-mand.sh arcadedb-snap:cb43e1e062 $j > verify-mand-8a3cec6094-jdk$j.txt 2>&1
done
echo done

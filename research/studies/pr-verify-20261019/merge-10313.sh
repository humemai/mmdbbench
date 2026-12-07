#!/usr/bin/env bash
# REMOVE WHEN: #10313's merge (52925c93d0) is verified and commented. Waits for the CI jars, then the four programs on the merge.
cd "$(dirname "$0")"; L=$HOME/build-scratch/jars-52925c93d0/arcadedb-lib
until [ "$(gh run view 39156677848 -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download 39156677848 -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
./run.sh 52925c93d0 r10302 r10304 edge gav
echo MV313-DONE

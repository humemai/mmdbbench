#!/usr/bin/env bash
# REMOVE WHEN: #10316's merge (0762d99b16) is verified and commented. Waits for #10313's merge run and the CI jars, then the four programs.
cd "$(dirname "$0")"; L=$HOME/build-scratch/jars-0762d99b16/arcadedb-lib
until grep -q MV313-DONE out/chain-merge-10313.log 2>/dev/null; do sleep 60; done
until [ "$(gh run view 39156828410 -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download 39156828410 -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
./run.sh 0762d99b16 r10302 r10304 edge gav
echo MV316-DONE

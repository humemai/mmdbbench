#!/usr/bin/env bash
# REMOVE WHEN: the merges of #10332 and #10333 are verified and commented. Waits for the CI jars of main 02c5cc9a69 (contains both), then the five programs the worklist names.
H=$(cd "$(dirname "$0")" && pwd); S=02c5cc9a69; RUN=39219588250; L=$HOME/build-scratch/jars-$S/arcadedb-lib
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
"$H/run-1213.sh" $S r10315 r10302 r10304 edge gav
echo MV1033x-DONE

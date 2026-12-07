#!/usr/bin/env bash
# REMOVE WHEN: #10303's merge (14ce29fb67) is verified and commented. Edge lists only (the view part is #10305): the
# #10263 issue runs on both JDKs, and the 40-vertex view workload's adjacency checks in both view modes, cores 8-11.
cd "$(dirname "$0")"; S=14ce29fb67; RUN=39146599321; L=$HOME/build-scratch/jars-$S/arcadedb-lib
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
SHAS=$S ./issue-runs.sh
./run.sh $S 25 SYNCHRONOUS 1 90; ./run.sh $S 25 ASYNCHRONOUS 1 90
for f in out/$S-25-*SYNCHRONOUS-1-90-v40-u1.txt; do echo "$f: adjacency problems $(grep -ac 'problems [1-9]' $f) of $(grep -ac 'RESULT seed .* | commits' $f)"; done
echo MV303-DONE

#!/usr/bin/env bash
# REMOVE WHEN: PR ArcadeData/arcadedb#10332 (issue #10315) is verified or dropped (2026-10-19). Downloads head jars, runs main then head sequentially.
cd "$(dirname "$0")"
SHA=78bc7bb61dd28e1fab369e0090c2aa1c75a7fa5e; S=${SHA:0:10}; ID=39164047183
until [ "$(gh run view $ID -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 20; done
mkdir -p ~/build-scratch/jars-$S/arcadedb-lib
gh run download $ID -R humemai/arcadedb-embedded-python -n arcadedb-lib -D ~/build-scratch/jars-$S/arcadedb-lib
cat ~/build-scratch/jars-$S/arcadedb-lib/BUILD-INFO.txt > out/$S-buildinfo.txt
./run.sh 0762d99b16 r10315 r10302 r10304 edge gav
./run.sh $S r10315 r10302 r10304 edge gav
echo ALLDONE > out/10315-done.txt

#!/usr/bin/env bash
# REMOVE WHEN: the #10303 view question is answered. The view modes on PR head 8350d92fec (fireEvents=false probe), 90 seeds each, cores 8-11.
cd "$(dirname "$0")"; L=$HOME/build-scratch/jars-8350d92fec/arcadedb-lib
until [ "$(gh run view 39134886499 -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download 39134886499 -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
./run.sh 8350d92fec 25 SYNCHRONOUS 1 90; ./run.sh 8350d92fec 25 ASYNCHRONOUS 1 90; SHAS=8350d92fec ./issue-runs.sh
for f in out/8350d92fec-25-*SYNCHRONOUS-1-90-v40-u1.txt; do echo "$f: view<records $(grep -a ' view | ' $f | awk '{for(i=1;i<=NF;i++) if($i=="edges"){e=$(i+1); r=$(i+3); gsub(/[()]/,"",r); if (e+0 < r+0) c++}} END{print c+0}') of $(grep -ac ' view | ' $f), adjacency problems $(grep -ac 'problems [1-9]' $f)"; done
echo VIEW-HEAD-DONE

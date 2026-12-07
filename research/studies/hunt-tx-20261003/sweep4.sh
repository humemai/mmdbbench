#!/usr/bin/env bash
cd "$(dirname "$0")"
for cfg in "12 300 70000 java rc doc" "12 300 70000 java rc vertex" "12 300 70000 sql rc vertex" "12 300 70000 cypher rc vertex" "12 300 70000 java rr doc" "12 300 30000 java rc doc" "2 2000 70000 java rc doc" "4 1000 70000 java rc doc"; do
  VERBOSE=1 bash rep.sh 3 H1c.java main 25 600 $cfg | grep -E "TALLY|RESULT|NO RESULT"
done
JOPTS="-Darcadedb.txPageSlotMerge=false" VERBOSE=1 bash rep.sh 3 H1c.java main 25 600 12 300 70000 java rc doc | grep -E "TALLY|RESULT"
JOPTS="-Darcadedb.txStaleReadCheck=false" VERBOSE=1 bash rep.sh 3 H1c.java main 25 600 12 300 70000 java rc doc | grep -E "TALLY|RESULT"

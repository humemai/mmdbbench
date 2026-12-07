#!/usr/bin/env bash
cd "$(dirname "$0")"
for cfg in "12 300 1 70000 0 doc" "12 300 2 70000 0 doc" "12 300 5 70000 0 doc" "4 900 40 70000 0 doc" "2 1800 40 70000 0 doc" "12 300 40 30000 0 doc" "12 300 40 66000 0 doc"; do
  VERBOSE=1 bash rep.sh 4 H1b.java main 25 600 $cfg | grep -E "TALLY|RESULT"
done
JOPTS="-Darcadedb.txPageSlotMerge=false" VERBOSE=1 bash rep.sh 4 H1b.java main 25 600 12 300 40 70000 0 doc | grep -E "TALLY|RESULT"

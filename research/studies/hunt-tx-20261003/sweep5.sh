#!/usr/bin/env bash
cd "$(dirname "$0")"
VERBOSE=1 bash rep.sh 6 H1b.java main 25 600 12 300 40 0 2000 vertex | grep -E "TALLY|RESULT"
JOPTS="-Darcadedb.txPageSlotMerge=false" VERBOSE=1 bash rep.sh 6 H1b.java main 25 600 12 300 40 0 2000 vertex | grep -E "TALLY|RESULT"
VERBOSE=1 bash rep.sh 6 H1b.java main 25 600 12 300 40 0 200 vertex | grep -E "TALLY|RESULT"
VERBOSE=1 bash rep.sh 6 H1b.java main 25 600 12 300 40 70000 0 vertex | grep -E "TALLY|RESULT"

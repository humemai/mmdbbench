#!/usr/bin/env bash
cd "$(dirname "$0")"
for cfg in "12 300 40 0 2000 doc" "12 300 40 0 2000 vertex" "12 300 40 100000 0 doc" "12 300 40 70000 0 doc" "12 300 40 100000 10 doc" "12 300 20 0 2000 doc"; do
  VERBOSE=1 bash rep.sh 4 H1b.java main 25 600 $cfg | grep -E "TALLY|RESULT"
done

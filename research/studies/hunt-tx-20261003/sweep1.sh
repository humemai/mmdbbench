#!/usr/bin/env bash
cd "$(dirname "$0")"
for cfg in "12 300 10 1000 J" "6 600 40 1000 J" "12 300 40 2000 J" "12 100 1 1000 J" "12 300 4 1000 J" "2 1800 40 1000 J" "12 300 40 500 J"; do
  SHOW=2 bash rep.sh 5 H1Growth.java main 25 600 $cfg | grep -E "TALLY|MISMATCH"
done

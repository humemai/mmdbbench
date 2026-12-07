#!/usr/bin/env bash
# cmp.sh NAME: version line of each output; diff of the bodies against b22b-25 (the "created" flag of 26.10.1 DDL rows removed, lines cut at 160 chars)
cd "$(dirname "$0")"; N=$1
norm() { tail -n +2 "$1" | sed -E 's/,"created":(true|false)//; s/ [0-9]+ ms//' | cut -c1-160; }
for L in b22b cecb 2691; do for J in 25 21; do echo "$L-$J: $(head -1 out/$N-$L-$J.txt | cut -c1-120)"; done; done
for L in b22b cecb 2691; do for J in 25 21; do
  [ "$L-$J" = "b22b-25" ] && continue
  if diff <(norm out/$N-b22b-25.txt) <(norm out/$N-$L-$J.txt) > /tmp/claude-1000/cmpdiff.txt 2>&1; then echo "diff b22b-25 vs $L-$J: identical"; else echo "diff b22b-25 vs $L-$J: DIFFERS"; head -14 /tmp/claude-1000/cmpdiff.txt; fi
done; done

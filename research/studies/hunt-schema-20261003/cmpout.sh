#!/usr/bin/env bash
# cmpout.sh Name...: diff a repro's stdout (without the version line and [stderr] lines) across builds against cecb JDK 25
cd "$(dirname "$0")/out"
for n in "$@"; do
  b=$(mktemp); grep -v '^  \[stderr\]' $n-cecb-25.txt | tail -n +2 | sed 's/\[[BFI]@[0-9a-f]*/[X@hash/g' > $b
  for c in cecb-21 oct-25 2691-25; do
    o=$(mktemp); grep -v '^  \[stderr\]' $n-$c.txt | tail -n +2 | sed 's/\[[BFI]@[0-9a-f]*/[X@hash/g' > $o
    if diff -q $b $o >/dev/null; then echo "$n $c: same as cecb-25"; else echo "$n $c: DIFFERS"; diff $b $o | head -8; fi
    rm -f $o
  done; rm -f $b
done

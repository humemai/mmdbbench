#!/usr/bin/env bash
shopt -s nullglob
cd "$(dirname "$0")/out"
declare -A seen
while true; do
  for f in */drive.log; do
    case "$f" in s-*|t1*|t2*|k25-w4-f0*|k25-w5-f2*|k25-w2b-f*|tm25-w2b*|tm25-w7-f2*) continue;; esac
    n=$(grep -c ' BAD ' "$f")
    if [ "$n" != "0" ] && [ "${seen[$f]}" != "$n" ]; then
      seen[$f]=$n
      echo "BAD x$n in $f: $(grep -A1 ' BAD ' "$f" | tail -2 | cut -c1-500)"
    fi
  done
  sleep 20
done

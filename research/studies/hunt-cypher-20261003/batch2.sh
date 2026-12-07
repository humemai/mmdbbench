#!/usr/bin/env bash
cd "$(dirname "$0")"
for spec in "t3 13 30 80" "t4 14 20 70" "t5 15 40 110"; do
  set -- $spec
  ./round2.sh "$1" "$2" "$3" "$4" plain gav 2>&1 | grep -E "SUMMARY"
  grep "^###" "out/$1-plain.cmp" | grep -v -E "toString\((datetime|localdatetime|time)" | cut -c1-250
done

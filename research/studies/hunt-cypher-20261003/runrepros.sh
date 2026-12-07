#!/usr/bin/env bash
# runrepros.sh NAME...   run each repro on main (JDK 25, 21), 417314c18 and 26.9.1 (JDK 25 and 21); stdout to out/repro/NAME.LIB-JDK.txt
cd "$(dirname "$0")"
for N in "$@"; do
  for spec in "main 25" "main 21" "oct 25" "oct 21" "2691 25" "2691 21"; do
    set -- $spec
    ./run.sh "$N.java" "$1" "$2" > "out/repro/$N.$1-$2.raw" 2>&1
    grep -v '^  \[stderr\]' "out/repro/$N.$1-$2.raw" > "out/repro/$N.$1-$2.txt"
    grep '^  \[stderr\]' "out/repro/$N.$1-$2.raw" | grep -v -E "terminally deprecated|polyglot engine uses a fallback" > "out/repro/$N.$1-$2.stderr" || true
  done
done

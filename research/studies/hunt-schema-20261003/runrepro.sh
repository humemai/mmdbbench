#!/usr/bin/env bash
# runrepro.sh Name...: runs repro/Name.java on cecb (JDK 25 and 21), oct (25), and 2691 (25); stdout to out/Name-LIB-JDK.txt, stdout+stderr to out/Name-LIB-JDK.log
H=$(cd "$(dirname "$0")" && pwd)
for n in "$@"; do
  for c in "cecb 25" "cecb 21" "oct 25" "2691 25"; do
    set -- $c
    LOG=$H/out/$n-$1-$2.log "$H/run.sh" "$H/repro/$n.java" "$1" "$2" > "$H/out/$n-$1-$2.txt" 2>&1
    echo "=== $n $1 JDK $2"; cat "$H/out/$n-$1-$2.txt"
  done
done

#!/usr/bin/env bash
cd "$(dirname "$0")"
one() { # label n lib jdk
  label=$1; n=$2; L=$3; K=$4; hit=0; lost_list=""
  for i in $(seq 1 $n); do
    line=$(timeout 900 ./run.sh drafts-src/LostUpdateGrowingVertices.java $L $K 2>/dev/null | grep "^txPageSlotMerge")
    sum=$(echo "$line" | sed -E 's/.*sum of n ([0-9]+).*/\1/')
    tot=$(echo "$line" | sed -E 's/.*committed updates ([0-9]+).*/\1/')
    if [ -z "$line" ]; then lost_list="$lost_list ERR"; continue; fi
    d=$((tot - sum)); lost_list="$lost_list $d"; [ $d -gt 0 ] && hit=$((hit+1))
  done
  echo "RATE $label: lost updates in $hit of $n runs; lost per run:$lost_list"
}
one "main jdk25" 20 main 25
one "main jdk21" 20 main 21
JOPTS="-Darcadedb.txPageSlotMerge=false" one "main jdk25 slotmerge=false" 20 main 25
one "417314c18 jdk25" 10 oct 25
one "417314c18 jdk21" 10 oct 21
one "26.9.1 jdk25" 10 2691 25
one "26.9.1 jdk21" 10 2691 21

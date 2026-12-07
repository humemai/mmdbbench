#!/usr/bin/env bash
cd "$(dirname "$0")"
for K in 25 21; do
  for et in U E; do
    n=10; [ $et = E ] && n=5
    hit=0; list=""
    for i in $(seq 1 $n); do
      line=$(timeout 600 ./run.sh H12UnidirChurn.java main $K 12 1000 2000 $et 2>/dev/null | grep RESULT)
      d=$(echo "$line" | sed -E 's/.*pointing at a deleted vertex ([0-9]+).*/\1/')
      list="$list $d"; [ "$d" != "0" ] && hit=$((hit+1))
    done
    echo "RATE jdk$K $et: edges to a deleted vertex left in $hit of $n runs; per run:$list"
  done
done

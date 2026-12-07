#!/usr/bin/env bash
# Parent's review: re-run every draft's repro on the newest main (b22b5e9954, HA-free copy) on JDK 25 and 21.
cd "$(dirname "$0")"
L=$HOME/build-scratch/hunt-schema/lib-b22b
for f in repro/*.java; do
  n=$(basename "$f" .java)
  for j in 25 21; do
    CPUS=0-3 ./run.sh "$f" "$L" $j > out/review/$n-b22b-$j.txt 2>&1
    echo "$n $j rc=$? lines=$(wc -l < out/review/$n-b22b-$j.txt)"
  done
done

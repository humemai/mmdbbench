#!/usr/bin/env bash
cd "$(dirname "$0")"
L=$HOME/build-scratch/hunt-schema/lib-b22b
for f in final/*.java; do n=$(basename $f .java); for j in 25 21; do
  s=$(date +%s); CPUS=0-3 ./run-p.sh $f $L $j > out-review/$n-b22b-$j.txt 2>&1; echo "$n $j rc=$? $(( $(date +%s)-s ))s lines=$(wc -l < out-review/$n-b22b-$j.txt)"
done; done

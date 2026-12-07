#!/usr/bin/env bash
cd "$(dirname "$0")"
for f in repro/*.java; do n=$(basename $f .java); for j in 25 21; do
  LOG=/dev/null CPUS=0-3 timeout 600 ./run.sh $f b22b $j > out-review/$n-b22b-$j.txt 2>&1
done; echo "$n done"; done
echo ALLDONE

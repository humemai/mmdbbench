#!/usr/bin/env bash
cd "$(dirname "$0")"
for K in 25 21; do
  hit=0
  for i in 1 2 3 4 5; do
    line=$(timeout 600 ./run.sh H2Del.java main $K 12 2000 5 UNIQUE sql 2>&1 | grep "^RESULT")
    echo "jdk$K run $i: $line"
    echo "$line" | grep -q "delete RecordNotFoundException" && hit=$((hit+1))
  done
  echo "jdk$K: RecordNotFoundException escaped the retry loop in $hit of 5 runs"
done

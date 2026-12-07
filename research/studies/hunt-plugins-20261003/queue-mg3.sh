#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd)
for i in $(seq 1 400); do grep -q "is the first bad commit" $H/out/bisect-sqlne.full && break; sleep 5; done
for f in MongoProjectionIgnored MongoRegexSilentEmpty; do
  $H/all.sh $H/mongo/$f.java
  LOG=$H/out/$f-real-mongo-7.txt SIDE=mongo $H/run.sh $H/mongo/$f.java b22b 25 > /dev/null 2>&1
done
$H/all.sh $H/sql/SqlNotEqualNull.java
echo queue-mg3 done

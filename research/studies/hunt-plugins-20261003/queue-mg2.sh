#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd)
for i in $(seq 1 360); do grep -q "queue-mg done" $H/out/_qm.log && break; sleep 5; done
f=MongoImplicitCreate
$H/all.sh $H/mongo/$f.java
LOG=$H/out/$f-real-mongo-7.txt SIDE=mongo $H/run.sh $H/mongo/$f.java b22b 25 > /dev/null 2>&1
echo queue-mg2 done

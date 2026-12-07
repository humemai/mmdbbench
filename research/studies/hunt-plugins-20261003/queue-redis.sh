#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd)
for f in RedisBinaryValue RedisIncrByFloat RedisIncrArgs; do
  $H/all.sh $H/redis/$f.java
  LOG=$H/out/$f-real-redis-7.txt SIDE=redis $H/run.sh $H/redis/$f.java b22b 25 > /dev/null 2>&1
done
echo queue-redis done

#!/usr/bin/env bash
cd "$(dirname "$0")"
for f in redis/RedisBinaryValue redis/RedisIncrByFloat redis/RedisIncrArgs; do n=$(basename $f); LOG=out-review/$n-real-redis-7.txt SIDE=redis ./run.sh $f.java b22b 25 > /dev/null 2>&1; echo "$n real-redis done"; done
for f in mongo/MongoDuplicateId mongo/MongoNotEqualMissing mongo/MongoBsonTypesDropped mongo/MongoSetDottedPath mongo/MongoReplaceOneId mongo/MongoImplicitCreate mongo/MongoProjectionIgnored mongo/MongoRegexSilentEmpty; do n=$(basename $f); LOG=out-review/$n-real-mongo-7.txt SIDE=mongo ./run.sh $f.java b22b 25 > /dev/null 2>&1; echo "$n real-mongo done"; done

#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd)
$H/all.sh $H/graphql/GraphqlNonLatinString.java
LOG=$H/out/GraphqlSupplementaryChar-b22b-25.txt $H/run.sh $H/graphql/GraphqlSupplementaryChar.java b22b 25 > /dev/null 2>&1
for f in MongoDuplicateId MongoNotEqualMissing MongoBsonTypesDropped MongoSetDottedPath MongoReplaceOneId; do
  $H/all.sh $H/mongo/$f.java
  LOG=$H/out/$f-real-mongo-7.txt SIDE=mongo $H/run.sh $H/mongo/$f.java b22b 25 > /dev/null 2>&1
done
echo queue-mg done

#!/usr/bin/env bash
H=$HOME/build-scratch; W=$H/wt-10582; A=$H/alloc-10582; rm -f $H/tests-10582.done
G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
T='com.arcadedb.index.**.*Test,RidHashSetTest,*Unique*Test,*Tombstone*Test,Issue4945*,*LSM*Test,*IndexTest,SparseNeighborsDuplicateSubIndexTest,Issue7477LightweightEdgeScanTest,CypherVectorQueryNodesDuplicateTest,TransactionIndex*Test'
docker run --rm -m 6g --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W maven:3.9-eclipse-temurin-21 \
  ./mvnw -B -pl engine test -Dtest="$T" -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.buildNumber.skip=true -DbuildNumber=local -Dmaven.javadoc.skip=true -DargLine="-Xmx3g" > $H/tests-10582.log 2>&1
echo "exit $?" >> $H/tests-10582.log
date -Is > $H/tests-10582.done

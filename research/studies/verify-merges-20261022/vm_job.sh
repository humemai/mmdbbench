#!/usr/bin/env bash
# REMOVE WHEN: the four merges of 2026-10-22 (#10571 d499b7e9c6, #10577 ee04bd202a, #10183 088e2e9db8, #10508 3daac72647) are verified, commented, and the inbox acked.
# usage: vm_job.sh SHA10   (run behind tools/quiet_build.sh, NEED_GB=6): per merge commit, JDK 21 then JDK 25: git archive of the merge,
# docker maven build of the engine with the PR's own tests + related classes (jar of the JDK 21 build becomes ~/build-scratch/jars-SHA10), then
# the original reproducer on that jar on both JDKs. Markers: logs/SHA10.state (progress), logs/SHA10.done (end).
set -u
S=$1; R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/verify-merges-20261022; L=$N/logs; V=$HOME/build-scratch/vm; mkdir -p $V
FULL=$(git -C $R rev-parse $S) || exit 1; JAR=$HOME/build-scratch/jars-$S; BASE=$HOME/build-scratch/jars-564fcc964f
state() { echo "$(date +%T) $*" >> $L/$S.state; }
: > $L/$S.state
case $S in
  d499b7e9c6) TESTS='Issue10568*,Issue8852*,Issue9917*,Issue10514*,LSMVectorIndexOrdinalMapFileTest,LSMVectorIndexGraphManifestTest,LSMVectorIndexPersistenceTest,LSMVectorIndexQuantizationComprehensiveTest,*PQ*,*Pq*,*Product*,*Reopen*' ;;
  ee04bd202a) TESTS='BucketPackedScanTest,com.arcadedb.engine.*Test,*Delete*Test,*Insert*Test,*Crash*Test,*Recover*Test,*Rollback*Test,*Reopen*Test,*ConcurrentBucket*Test,*Wal*Test,*WAL*Test,*Transaction*Test' ;;
  088e2e9db8) TESTS='CypherGroupedCountRepeatedVariableIssue10182Test,CypherCountPushDownRepeatedVariableIssue8941Test,*Count*Test,*Aggregat*Test,*GroupBy*Test,*Cypher*Optimiz*Test,OpenCypher*Test' ;;
  3daac72647) TESTS='Issue10507ReadOnlyCloseTest,*ReadOnly*Test,*Reopen*Test,*Recover*Test,com.arcadedb.engine.*Test,*Transaction*Test' ;;
  *) echo "unknown $S"; exit 2 ;;
esac
build() { # JDK
  local J=$1; local SRC=$V/src-$S-$J; rm -rf $SRC $V/home-$J; mkdir -p $SRC $V/home-$J; git -C $R archive $FULL | tar -x -C $SRC
  state "build+tests JDK $J start"
  docker run --rm --name vm-$S-$J --cpuset-cpus 4-15 -m 8g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $V/home-$J:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-$J nice -n 10 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -DbuildNumber=$FULL -pl engine -am package \
    -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dtest="$TESTS" > $L/build-$S-jdk$J.log 2>&1
  local rc=$?; grep -E "Tests run:.*Fail|BUILD|ERROR\]" $L/build-$S-jdk$J.log | tail -6 > $L/build-$S-jdk$J.summary
  grep -E "^\[(INFO|WARNING|ERROR)\] Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+$" $L/build-$S-jdk$J.log | tail -1 >> $L/build-$S-jdk$J.summary
  state "build+tests JDK $J rc=$rc: $(tail -1 $L/build-$S-jdk$J.summary)"; return $rc
}
build 21; rc21=$?
if [ $rc21 -eq 0 ]; then
  rm -rf $JAR; mkdir -p $JAR; cp -rL $BASE/arcadedb-lib $JAR/arcadedb-lib; rm -f $JAR/arcadedb-lib/arcadedb-engine-*.jar
  cp $V/src-$S-21/engine/target/arcadedb-engine-26.11.1-SNAPSHOT.jar $JAR/arcadedb-lib/
  # ee04bd202a is after the jvector 4.0.2 bump (4c989d6919): same lib dir, jvector swapped
  if [ $S = ee04bd202a ]; then rm -f $JAR/arcadedb-lib/jvector-*.jar; cp $HOME/build-scratch/jars-7691-jv402/arcadedb-lib/jvector-4.0.2.jar $JAR/arcadedb-lib/; fi
  echo "$FULL (engine jar of the JDK 21 docker build; other jars from 564fcc964f$( [ $S = ee04bd202a ] && echo ', jvector 4.0.2'))" > $JAR/BUILD-INFO.txt
  sha256sum $JAR/arcadedb-lib/arcadedb-engine-*.jar >> $JAR/BUILD-INFO.txt
fi
build 25; rc25=$?
[ $rc21 -eq 0 ] || { state "JDK 21 build failed; probes skipped"; touch $L/$S.done; exit 1; }
state "probes start"
bash $N/vm_probe.sh $S $JAR $BASE >> $L/$S.state 2>&1
state "ALL DONE tests21=$rc21 tests25=$rc25"
touch $L/$S.done

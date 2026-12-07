#!/usr/bin/env bash
# usage: test_job.sh "21 25"   (behind tools/quiet_build.sh, NEED_GB=6 JOB_MEM_GB=7 HEAVY_CPUS=${HEAVY_CPUS:-8-15}): engine tests of the item 3 branch in docker maven. Done-line: logs/tests-jdkJ.done
set -u
W=$BUILD_SCRATCH/wt-10656-varint; N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-10656-varint-20261026; L=$N/logs; mkdir -p $L
TESTS='Issue10656VarintAllocationTest,Binary*Test,com.arcadedb.engine.*Test,com.arcadedb.database.*Test,com.arcadedb.serializer.*Test,*Bucket*Test,*Chunk*Test,*Placeholder*Test,*Scan*Test,*Record*Test,QueryTest,SelectStatementExecutionTest,SQLScriptTest'
for J in $1; do
  H=$HOME/build-scratch/p10656-home-$J; SRC=$HOME/build-scratch/p10656-src-$J; rm -rf $SRC $H; mkdir -p $H $SRC; git -C $W archive HEAD | tar -x -C $SRC
  docker run --rm --name p10656-test-$J --cpuset-cpus ${HEAVY_CPUS:-8-15} -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-$J nice -n 10 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -pl engine -am test -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dsurefire.timeout=3000 -Dtest="$TESTS" > $L/tests-jdk$J.log 2>&1
  rc=$?
  { echo "rc=$rc"; grep -E "Tests run:.*Fail|BUILD|ERROR\]" $L/tests-jdk$J.log | tail -8; } > $L/tests-jdk$J.done
  rm -rf $SRC
done

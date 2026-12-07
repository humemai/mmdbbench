#!/bin/bash
# full matrix: gen per build, then per jdk x build x variant: check, single, scale; then control and 8-thread JFR
cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/discussion-9391-20261018
export D=$(cat D.txt); OUT=results; mkdir -p $OUT $D/main $D/rel
for b in main rel; do for v in noidx idx; do [ -d $D/$b/db-$v ] || ./run.sh 25 $b gen $v >/dev/null 2>&1; done; done
for jdk in 25 21; do for b in main rel; do for v in noidx idx; do
  f=$OUT/$jdk-$b-$v.txt; : > $f
  for m in check single scale; do ./run.sh $jdk $b $m $v 5 2>&1 | grep -E '^(JAVA|RESULT|SINGLE|SCALE|UPDATE|update)|Exception' >> $f; done
done; done; done
for b in main rel; do ./run.sh 25 $b control idx 20 2>&1 | grep -E '^(JAVA|CONTROL)|Exception' > $OUT/control-25-$b-idx.txt; done
JFR=s8.jfr ./run.sh 25 main loop idx 30 8 2>&1 | grep LOOP > $OUT/jfr8.log
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/d -v "$D/main:/d" eclipse-temurin:25-jdk bash -c 'jfr print --stack-depth 64 --events jdk.ExecutionSample /d/s8.jfr > /d/s8.txt; jfr print --stack-depth 30 --events jdk.JavaMonitorEnter /d/s8.jfr > /d/s8mon.txt; jfr print --stack-depth 30 --events jdk.ThreadPark /d/s8.jfr > /d/s8park.txt; jfr summary /d/s8.jfr | grep -E "ExecutionSample|JavaMonitorEnter|ThreadPark"' > $OUT/jfr8-summary.txt 2>&1
echo DONE > $OUT/DONE

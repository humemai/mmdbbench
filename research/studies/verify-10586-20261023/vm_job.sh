#!/usr/bin/env bash
# REMOVE WHEN: #10586 (merge 3ff2a7ce14, our #10584) is verified, commented, and the inbox acked.
# usage: vm_job.sh   (run behind tools/quiet_build.sh, NEED_GB=6 JOB_MEM_GB=7 HEAVY_CPUS=4,5,8-15): git archive of the merge, JDK 21 then JDK 25: docker maven build of the engine with the PR's own tests +
# the whole index.vector package; then the engine jars of the merge and its first parent (the "before"; jars of the original base 564fcc964f exist for the #10568 control) and our reproducers on both, both JDKs (vm_probe.sh).
# Untimed: no timing claim comes out of this folder. Markers: logs/state, logs/done. Cores 6-7 are the timed A/B pair: never used here.
set -u
S=3ff2a7ce14; R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/verify-10586-20261023; L=$N/logs; V=$HOME/build-scratch/vm; mkdir -p $V $L
FULL=$(git -C $R rev-parse $S) || exit 1; PAR=$(git -C $R rev-parse --short=10 $FULL^1); CPUS=4,5,8-15
JAR=$HOME/build-scratch/jars-$S; PJAR=$HOME/build-scratch/jars-$PAR; OJAR=$HOME/build-scratch/jars-564fcc964f
state() { echo "$(date +%T) $*" >> $L/state; }
: > $L/state; rm -f $L/done
PL=engine
# the PR's tests: Issue10568ProductReopenOrdinalMapTest (+8 cases), Issue9796PQFileIndexTest; related: PQ/Product/ordinal-map/manifest/reopen classes and the whole index.vector package
TESTS='Issue10568ProductReopenOrdinalMapTest,Issue9796PQFileIndexTest,LSMVectorIndexOrdinalMapFileTest,LSMVectorIndexGraphManifestTest,Issue8852*,Issue9917*,Issue10514*,LSMVectorIndexPersistenceTest,LSMVectorIndexQuantizationComprehensiveTest,*PQ*,*Pq*,*Product*,*OrdinalMap*,*GraphManifest*,*Reopen*,com.arcadedb.index.vector.*Test'
dk() { local J=$1 NM=$2 H=$3 SRC=$4; shift 4
  docker run --rm --name $NM --cpuset-cpus $CPUS -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-$J nice -n 10 "$@"; }
MV="-B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true"
build() { local J=$1; local SRC=$V/src-$S-$J; rm -rf $SRC $V/home-$J-$S; mkdir -p $SRC $V/home-$J-$S; git -C $R archive $FULL | tar -x -C $SRC
  state "build+tests JDK $J start (modules $PL)"
  dk $J vm10586-$S-$J $V/home-$J-$S $SRC ./mvnw $MV -DbuildNumber=$FULL -pl $PL -am package -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dsurefire.timeout=${VM_TEST_TIMEOUT_S:-1800} -Dtest="$TESTS" > $L/build-jdk$J.log 2>&1
  local rc=$?; grep -E "Tests run:.*Fail|BUILD|ERROR\]" $L/build-jdk$J.log | tail -6 > $L/build-jdk$J.summary
  grep -E "^\[(INFO|WARNING|ERROR)\] Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+$" $L/build-jdk$J.log | tail -1 >> $L/build-jdk$J.summary
  grep -E "Tests run:.*in com\.arcadedb" $L/build-jdk$J.log | sed 's/^\[[A-Z]*\] //' > $L/tests-jdk$J.txt
  state "build+tests JDK $J rc=$rc: $(tail -1 $L/build-jdk$J.summary)"; rm -rf $SRC; return $rc
}
ensure_jar() { local s=$1 J=$HOME/build-scratch/jars-$1 f; f=$(git -C $R rev-parse $1)
  exec 6>$V/.jar-$s.lock; flock 6
  if [ ! -f $J/BUILD-INFO.txt ]; then
    local SRC=$V/jsrc-$s; rm -rf $SRC $V/jhome-$s $J.tmp; mkdir -p $SRC $V/jhome-$s $J.tmp/arcadedb-lib; git -C $R archive $f | tar -x -C $SRC
    state "jar $s start"
    dk 21 vm10586-jar-$s $V/jhome-$s $SRC bash -c "./mvnw $MV -q -DbuildNumber=$f -Dmaven.test.skip=true -pl engine -am package && ./mvnw -B -q -pl engine dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=/src/libdeps" > $L/jar-$s.log 2>&1
    local e; e=$(ls $SRC/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
    if [ -n "$e" ]; then cp $SRC/libdeps/*.jar $J.tmp/arcadedb-lib/; cp $e $J.tmp/arcadedb-lib/
      { echo "$f (engine jar + runtime deps of that commit, JDK 21 docker build, -Dmaven.test.skip)"; sha256sum $J.tmp/arcadedb-lib/arcadedb-engine-*.jar; } > $J.tmp/BUILD-INFO.txt
      rm -rf $J; mv $J.tmp $J; state "jar $s ok"; else state "jar $s FAILED (see logs/jar-$s.log)"; rm -rf $J.tmp; fi
    rm -rf $SRC
  fi
  flock -u 6; exec 6>&-; [ -f $J/BUILD-INFO.txt ]
}
build 21; rc21=$?
build 25; rc25=$?
ok=1; ensure_jar $S || ok=0; ensure_jar $PAR || ok=0
if [ $ok = 1 ]; then state "probes start (merge $S, parent $PAR)"; bash $N/vm_probe.sh $S $JAR $PJAR $OJAR >> $L/state 2>&1; else state "a jar build failed; probes skipped"; fi
state "ALL DONE tests21=$rc21 tests25=$rc25"
touch $L/done

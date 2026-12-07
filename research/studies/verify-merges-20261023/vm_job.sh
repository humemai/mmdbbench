#!/usr/bin/env bash
# REMOVE WHEN: the six merges of 2026-10-22/23 (#10564 c0f96479da, #10565 990b2127b1, #10572 93a5781ed5, #10621 d8ea9ec589, #10625 98263fb1ad, #10629 e382db4fbc) are verified, commented, and the inbox acked.
# usage: vm_job.sh SHA10   (run behind tools/quiet_build.sh, NEED_GB=6 JOB_MEM_GB=7 HEAVY_CPUS=4,5,8-15): per merge commit, JDK 21 then JDK 25: git archive of the merge,
# docker maven build of the engine (#10564: all touched server modules) with the PR's own tests + related classes; then (if the merge has probes) the engine jars of the merge,
# its first parent (the "before") and, for #10572, the original base 564fcc964f, and the original reproducers on them, both JDKs (vm_probe.sh).
# Untimed: no timing claim comes out of this folder. Markers: logs/SHA10.state (progress), logs/SHA10.done (end). Cores 6-7 are the timed A/B pair: never used here.
set -u
S=$1; R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/verify-merges-20261023; L=$N/logs; V=$HOME/build-scratch/vm; mkdir -p $V $L
FULL=$(git -C $R rev-parse $S) || exit 1; PAR=$(git -C $R rev-parse --short=10 $FULL^1); CPUS=4,5,8-15
JAR=$HOME/build-scratch/jars-$S; PJAR=$HOME/build-scratch/jars-$PAR; OJAR=$HOME/build-scratch/jars-564fcc964f
state() { echo "$(date +%T) $*" >> $L/$S.state; }
: > $L/$S.state
PL=engine
case $S in
  c0f96479da) PL=engine,server,bolt,grpcw,ha-raft,mongodbw,postgresw,redisw  # #10553 #10522 #10426: wire-protocol modules; the Python JSON writers (#10522) need a wheel: not built here
    TESTS='ErrorCategoryTest,Issue7624BoltErrorCategoryCoverageTest,GrpcErrorMapperTest,Issue10426RestoreBackupOrderTest,Issue7139RetainedBackupNotDestroyedTest,Issue10553MongoHeldDatabaseTest,MongoDBErrorClassificationTest,Issue10533PostgresHeldDatabaseTest,Issue10553RedisHeldDatabaseTest,RedisErrorClassificationTest,Issue10553DatabaseHeldTest,*ErrorCategory*,*ErrorClassification*,*ErrorMapper*,*HeldDatabase*,*Snapshot*Test' ;;
  990b2127b1) # #10523 #10559 #10560
    TESTS='Issue10560TimeSeriesBoundNotALongTest,Issue10523StringLengthCountsCharactersTest,CypherQuantifiedPathPatternSelfLoopScopeIssue10559Test,Issue10560DateTimeAgainstNumberTest,DateUtilsCompareNumberAndTemporalTest,*QuantifiedPath*Test,*TimeSeries*Test,*DateUtils*Test,*Between*Test,*FetchFromIndex*Test,*IndexCondition*Test,*Length*Test,*CypherFunction*Test' ;;
  93a5781ed5) # #10521 #10507 #10346 (the gremlin test of the PR needs the gremlin module: not built here)
    TESTS='Issue10507ReadOnlyOpenCloseWritesNothingTest,StatementSavepointPageBytesTest,StatementSavepointRandomTest,StatementSavepointTest,TransactionContextStatementStateTest,Issue10521Phase2ConclusionInterruptFlagTest,PageUndoLogTest,Issue10379FailedStatementInCallerTransactionTest,Issue10482StatementGuardGapsTest,InsertOnDuplicateKeySkipTest,Issue10194FailedStatementKeepsNoPartialRowsTest,*ReadOnly*Test,*Reopen*Test,*Recover*Test,*Rollback*Test,*Transaction*Test,*Wal*Test,*WAL*Test,*Vector*Persist*Test,*LSMVectorIndex*Test' ;;
  d8ea9ec589) # #10607 #10606 #10582
    TESTS='Issue10397Bm25AnalyzerDriftTest,Issue10606Bm25LengthSignatureTest,Issue10582LsmGetAllocationTest,FullTextIndexMetadataLengthSignatureTest,Issue10607ResultUnwrappedForEveryLabelTest,RidHashSetTest,*FullText*Test,*Bm25*Test,*BM25*Test,*LSMTree*Test,*BinarySerializer*Test,*BinaryTypes*Test' ;;
  98263fb1ad) # #10580 #10575
    TESTS='Issue10575GavRowPendingRestoreTest,Issue10580DfsBoundedWalkTest,*Algo*Test,*GraphAnalyticalView*Test,*Gav*Test,*Olap*Test' ;;
  e382db4fbc) # #10612 #10611 #10609 (our #10609 is the Postgres IT flake: failsafe, not run here; the PR's engine tests are the check)
    TESTS='BucketHoleScanTest,PageUndoLogTest,FunctionOptionsTest,Issue10611VectorNeighborsArgumentsTest,Issue6391VectorSparseAnnGuardsTest,Issue10609ForwardedTimeoutCapturedByTheBuilderTest,Issue10609CorrelatedSubqueryScanTest,com.arcadedb.engine.*Test,*Timeout*Test,*Subquery*Test,*ParallelTypeScan*Test,*VectorNeighbors*Test,*SQLFunctionVector*Test' ;;
  *) echo "unknown $S"; exit 2 ;;
esac
dk() { # JDK NAME HOMEDIR SRC CMD... : maven container, off cores 0-3 and 6-7
  local J=$1 NM=$2 H=$3 SRC=$4; shift 4
  docker run --rm --name $NM --cpuset-cpus $CPUS -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-$J nice -n 10 "$@"; }
MV="-B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true"
build() { # JDK: the tests
  local J=$1; local SRC=$V/src-$S-$J; rm -rf $SRC $V/home-$J-$S; mkdir -p $SRC $V/home-$J-$S; git -C $R archive $FULL | tar -x -C $SRC
  state "build+tests JDK $J start (modules $PL)"
  dk $J vm23-$S-$J $V/home-$J-$S $SRC ./mvnw $MV -DbuildNumber=$FULL -pl $PL -am package -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dsurefire.timeout=${VM_TEST_TIMEOUT_S:-1800} -Dtest="$TESTS" > $L/build-$S-jdk$J.log 2>&1
  local rc=$?; grep -E "Tests run:.*Fail|BUILD|ERROR\]" $L/build-$S-jdk$J.log | tail -6 > $L/build-$S-jdk$J.summary
  grep -E "^\[(INFO|WARNING|ERROR)\] Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+$" $L/build-$S-jdk$J.log | tail -1 >> $L/build-$S-jdk$J.summary
  grep -E "Tests run:.*in com\.arcadedb" $L/build-$S-jdk$J.log | sed 's/^\[[A-Z]*\] //' > $L/tests-$S-jdk$J.txt   # one line per test class
  state "build+tests JDK $J rc=$rc: $(tail -1 $L/build-$S-jdk$J.summary)"; rm -rf $SRC; return $rc
}
ensure_jar() { # SHA10: engine jar + runtime deps of that commit, JDK 21 build without tests, cached in ~/build-scratch/jars-SHA10 (flock: two jobs may need the same one)
  local s=$1 J=$HOME/build-scratch/jars-$1 f; f=$(git -C $R rev-parse $1)
  exec 6>$V/.jar-$s.lock; flock 6
  if [ ! -f $J/BUILD-INFO.txt ]; then
    local SRC=$V/jsrc-$s; rm -rf $SRC $V/jhome-$s $J.tmp; mkdir -p $SRC $V/jhome-$s $J.tmp/arcadedb-lib; git -C $R archive $f | tar -x -C $SRC
    state "jar $s start"
    dk 21 vm23-jar-$s $V/jhome-$s $SRC bash -c "./mvnw $MV -q -DbuildNumber=$f -Dmaven.test.skip=true -pl engine -am package && ./mvnw -B -q -pl engine dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=/src/libdeps" > $L/jar-$s.log 2>&1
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
if [ $S != c0f96479da ]; then
  ok=1; ensure_jar $S || ok=0; ensure_jar $PAR || ok=0
  if [ $ok = 1 ]; then state "probes start (merge $S, parent $PAR)"; bash $N/vm_probe.sh $S $JAR $PJAR $OJAR >> $L/$S.state 2>&1; else state "a jar build failed; probes skipped"; fi
fi
state "ALL DONE tests21=$rc21 tests25=$rc25"
touch $L/$S.done

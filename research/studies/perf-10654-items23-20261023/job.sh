#!/usr/bin/env bash
# usage: job.sh   (run behind tools/quiet_build.sh, NEED_GB=6 JOB_MEM_GB=7). The whole pipeline of the PR for items 2 and 3 of ArcadeData/arcadedb#10654:
# 1) engine jars of the base and the branch, 2) the allocation harness on both, JDK 21 and 25, 3) the engine tests on the branch, JDK 21 and 25,
# 4) only if all of it is green: push to fork and open the PR, its body generated from the outputs (gen_body.py). Untimed: no timing claim comes out of here.
# REMOVE WHEN: the PR for items 2 and 3 of ArcadeData/arcadedb#10654 is merged or closed.
set -u
R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/perf-10654-items23-20261023; L=$N/logs; V=$HOME/build-scratch/p10654; WT=$HOME/build-scratch/wt-10654-items23
BASE=ad9ebddead; HEADSHA=3729365e21; BRANCH=perf/10654-lsm-lookup-allocs
mkdir -p $V $L; CPUS=4,5,8-15; ROWS=${ROWS:-2000000}
state() { echo "$(date +%T) $*" >> $L/pipeline.state; }
: > $L/pipeline.state; rm -f $L/pipeline.done
dk() { local J=$1 NM=$2 H=$3 SRC=$4; shift 4
  docker run --rm --name $NM --cpuset-cpus $CPUS -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-$J nice -n 10 "$@"; }
MV="-B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true"
fin() { state "$1"; touch $L/pipeline.done; exit ${2:-1}; }
ensure_jar() { # SHA10 -> $V/jars-SHA10 (engine jar + runtime deps, JDK 21 build, no tests)
  local s=$1 J=$V/jars-$1 f; f=$(git -C $WT rev-parse $1)
  [ -f $J/BUILD-INFO.txt ] && return 0
  local SRC=$V/jsrc-$s; rm -rf $SRC $V/jhome-$s $J.tmp; mkdir -p $SRC $V/jhome-$s $J.tmp
  git -C $WT archive $f | tar -x -C $SRC; state "jar $s start"
  dk 21 p10654-jar-$s $V/jhome-$s $SRC bash -c "./mvnw $MV -q -DbuildNumber=$f -Dmaven.test.skip=true -pl engine -am package && ./mvnw -B -q -pl engine dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory=/src/libdeps" > $L/jar-$s.log 2>&1
  local e; e=$(ls $SRC/engine/target/arcadedb-engine-*.jar 2>/dev/null | grep -vE 'sources|tests|javadoc' | head -1)
  if [ -n "$e" ]; then cp $SRC/libdeps/*.jar $J.tmp/; cp $e $J.tmp/; { echo "$f"; sha256sum $J.tmp/arcadedb-engine-*.jar; } > $J.tmp/BUILD-INFO.txt; rm -rf $J; mv $J.tmp $J; state "jar $s ok"; else state "jar $s FAILED"; rm -rf $J.tmp; fi
  rm -rf $SRC; [ -f $J/BUILD-INFO.txt ]
}
ensure_jar $BASE && ensure_jar $HEADSHA || fin "JAR BUILD FAILED"

# 3 first (cheap to fail): the engine tests on the branch head, both JDKs
TESTS='Issue10654LsmLookupAllocationTest,LSMTreeIndexBloomFilterTest,Issue5517BloomFilterTest,Issue10582LsmGetAllocationTest,Issue10654PageIdHashCodeTest,*LSMTree*Test,LSM*Test,*BloomFilter*Test,*UniqueIndex*Test,PageManager*Test,com/arcadedb/index/**/*Test,com/arcadedb/engine/**/*Test'
SKIP_TESTS=0
if [ "$(cat $L/tests-head.txt 2>/dev/null)" = "$HEADSHA" ] && grep -q " 0 failures, 0 errors" $L/tests-jdk21.txt && grep -q " 0 failures, 0 errors" $L/tests-jdk25.txt; then
  SKIP_TESTS=1; state "tests skipped: same HEADSHA $HEADSHA already green: JDK 21 [$(cat $L/tests-jdk21.txt)] JDK 25 [$(cat $L/tests-jdk25.txt)]"
fi
for J in 21 25; do
  [ $SKIP_TESTS = 1 ] && continue
  SRC=$V/tsrc-$J; rm -rf $SRC $V/thome-$J; mkdir -p $SRC $V/thome-$J; git -C $WT archive $HEADSHA | tar -x -C $SRC
  state "tests JDK $J start"
  dk $J p10654-t-$J $V/thome-$J $SRC ./mvnw $MV -DbuildNumber=$HEADSHA -pl engine -am package -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dsurefire.timeout=3600 -Dtest="$TESTS,!Issue7089NaNTransparentSumAvgTest" > $L/build-jdk$J.log 2>&1
  rc=$?
  grep -E "^\[(INFO|WARNING|ERROR)\] Tests run: [0-9]+, Failures: [0-9]+, Errors: [0-9]+, Skipped: [0-9]+$" $L/build-jdk$J.log | tail -1 > $L/summary-jdk$J.txt
  grep -E "Tests run:.*in com\.arcadedb" $L/build-jdk$J.log | sed 's/^\[[A-Z]*\] //' > $L/tests-classes-jdk$J.txt
  sed -E 's/^\[[A-Z]*\] Tests run: ([0-9]+), Failures: ([0-9]+), Errors: ([0-9]+), Skipped: ([0-9]+)$/\1 tests, \2 failures, \3 errors, \4 skipped/' $L/summary-jdk$J.txt > $L/tests-jdk$J.txt
  state "tests JDK $J rc=$rc: $(cat $L/tests-jdk$J.txt)"
  rm -rf $SRC
  if [ $rc != 0 ] || ! grep -q "tests" $L/tests-jdk$J.txt; then fin "TESTS FAILED on JDK $J (see logs/build-jdk$J.log); no PR"; fi
done

[ $SKIP_TESTS = 1 ] || echo $HEADSHA > $L/tests-head.txt

# 2: the allocation harness
: > $L/results.txt
for J in 21 25; do for side in base branch; do
  S=$BASE; [ $side = branch ] && S=$HEADSHA
  state "harness JDK $J $side ($S) rows=$ROWS"; mkdir -p $V/data-$J-$side
  { echo "### jdk=$J side=$side sha=$S rows=$ROWS"
    docker run --rm --name p10654-h-$J-$side --cpuset-cpus $CPUS -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -v $V/jars-$S:/jars:ro -v $N:/harness:ro -v $V/data-$J-$side:/data -w /data \
      maven:3.9-eclipse-temurin-$J nice -n 10 java -XX:+UseSerialGC -Xmx4g -cp "/jars/*" /harness/Harness.java $ROWS /data/db; echo "rc=$?"; } >> $L/results.txt 2>&1
  rm -rf $V/data-$J-$side
done; done
[ "$(grep -c '^rc=0$' $L/results.txt)" = 4 ] && [ "$(grep -c '^DONE$' $L/results.txt)" = 4 ] || fin "HARNESS FAILED (see logs/results.txt); no PR"
python3 $N/gen_body.py $N $BASE $HEADSHA > $L/pr-body.md 2> $L/body.err || fin "BODY FAILED: $(tail -1 $L/body.err | cut -c1-300); no PR"
# 2026-10-23: the first pass failed only on Issue7089NaNTransparentSumAvgTest, red on main since before this branch (#10638); it is left out of the run and the body says so
python3 - "$L/pr-body.md" <<'PYEOF' || fin "BODY NOTE FAILED"
import sys
p = sys.argv[1]; s = open(p).read(); m = "\n\U0001F916 Generated with"
note = "`Issue7089NaNTransparentSumAvgTest` is left out of the run above: it fails on main too (#10638), independently of this change.\n"
assert m in s
open(p, "w").write(s.replace(m, "\n" + note + m, 1))
PYEOF
state "green on both JDKs; pushing"

# 4: push and open the PR
git -C $WT push fork $HEADSHA:refs/heads/$BRANCH >> $L/push.log 2>&1 || fin "PUSH FAILED (see logs/push.log)"
TITLE=$(git -C $WT log -1 --format=%s $HEADSHA)
gh pr create --repo ArcadeData/arcadedb --base main --head tae898:$BRANCH --title "$TITLE" --body-file $L/pr-body.md > $L/pr.url 2> $L/pr.err || fin "PR CREATE FAILED (see logs/pr.err)"
fin "PR OPENED: $(cat $L/pr.url)" 0

#!/usr/bin/env bash
# REMOVE WHEN: the e382db4fbc Issue6125SnapshotBarrierAndCapTest close hang (README.md here) is explained and its upstream issue is filed or dropped.
# Part B: same as loop_job.sh but each run is the whole engine test set of vm_job.sh for e382db4fbc (one JVM, ~3.5 min), per-run timeout 600 s, results-pkg.tsv. usage: loop_job_pkg.sh N JDK...
# Per JDK: one docker maven container; builds e382db4fbc and its first parent (engine + test classes, no tests), then N interleaved rounds of
# ONLY Issue6125SnapshotBarrierAndCapTest on each (surefire:test, own JVM per run), per-run timeout 120 s; on timeout a jstack of the fork is
# saved (logs/hang-SHA-jdkJ-iI.jstack) and the run is counted as HANG. Result lines: results-pkg.tsv = jdk  commit(merge|parent)  round  verdict  seconds.
# Untimed: no timing claim comes out of this folder.
set -u
N=$1; shift
R=$HOME/repos/humemai/arcadedb-embedded-python; D=$R/.notes/bench/repros/close-hang-e382db4fbc-20261023; L=$D/logs; V=$HOME/build-scratch/close-hang; mkdir -p $V $L
M=$(git -C $R rev-parse e382db4fbc); P=$(git -C $R rev-parse $M^1)
for J in "$@"; do
  rm -rf $V/m-$J $V/p-$J $V/home-$J; mkdir -p $V/m-$J $V/p-$J $V/home-$J
  git -C $R archive $M | tar -x -C $V/m-$J; git -C $R archive $P | tar -x -C $V/p-$J
  cat > $V/inner-pkg-$J.sh <<INNER
#!/usr/bin/env bash
N=$N; J=$J; T='BucketHoleScanTest,PageUndoLogTest,FunctionOptionsTest,Issue10611VectorNeighborsArgumentsTest,Issue6391VectorSparseAnnGuardsTest,Issue10609ForwardedTimeoutCapturedByTheBuilderTest,Issue10609CorrelatedSubqueryScanTest,com.arcadedb.engine.*Test,*Timeout*Test,*Subquery*Test,*ParallelTypeScan*Test,*VectorNeighbors*Test,*SQLFunctionVector*Test'
MV="-B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true"
for w in m p; do
  ( cd /w/\$w && ./mvnw \$MV -DbuildNumber=x -pl engine -am test-compile -Dmaven.test.skip.exec=true > /out/pkgbuild-\$w-jdk\$J.log 2>&1 ; echo "build \$w jdk\$J rc=\$?" >> /out/progress-pkg.txt )
done
for i in \$(seq 1 \$N); do
  for w in m p; do
    name=merge; [ \$w = p ] && name=parent
    cd /w/\$w; t0=\$(date +%s)
    ./mvnw \$MV -DbuildNumber=x -pl engine -am surefire:test -Dtest="\$T" -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false > /out/pkgrun-\$name-jdk\$J-i\$i.log 2>&1 &
    mp=\$!; v=""
    while kill -0 \$mp 2>/dev/null; do
      el=\$(( \$(date +%s) - t0 ))
      if [ \$el -ge 600 ]; then
        fp=\$(jps -l | awk '/ForkedBooter/{print \$1}' | head -1)
        [ -n "\$fp" ] && jstack \$fp > /out/pkghang-\$name-jdk\$J-i\$i.jstack 2>&1
        kill -9 \$fp \$mp 2>/dev/null; wait \$mp 2>/dev/null; v=HANG; break
      fi
      sleep 1
    done
    if [ -z "\$v" ]; then wait \$mp; rc=\$?; if [ \$rc = 0 ] && grep -q "Tests run: [0-9]*, Failures: 0, Errors: 0, Skipped: [0-9]*$" /out/pkgrun-\$name-jdk\$J-i\$i.log; then v=PASS; else v=FAIL_rc\$rc; fi; fi
    printf '%s\t%s\t%s\t%s\t%s\n' \$J \$name \$i \$v \$(( \$(date +%s) - t0 )) >> /out/results-pkg.tsv
    pkill -9 -f ForkedBooter 2>/dev/null
  done
done
echo "jdk\$J DONE" >> /out/progress-pkg.txt
INNER
  docker run --rm --name closehangpkg-$J --cpuset-cpus 4,5,8-15 -m 5g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" \
    -v $V/home-$J:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $V/m-$J:/w/m -v $V/p-$J:/w/p -v $L:/out -v $V/inner-pkg-$J.sh:/inner.sh:ro \
    maven:3.9-eclipse-temurin-$J nice -n 10 bash /inner.sh > $L/container-jdk$J.out 2>&1
  mv $L/results-pkg.tsv $L/results-pkg.tsv.tmp 2>/dev/null && mv $L/results-pkg.tsv.tmp $L/results-pkg.tsv
done
cp $L/results-pkg.tsv $D/results-pkg.tsv 2>/dev/null
touch $D/DONE-pkg

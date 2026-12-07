#!/usr/bin/env bash
# REMOVE WHEN: the e382db4fbc Issue6125SnapshotBarrierAndCapTest close hang (README.md here) is explained and its upstream issue is filed or dropped.
# usage (behind tools/quiet_build.sh, NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=4,5,8-15): loop_job.sh N JDK...   e.g. loop_job.sh 20 21 25
# Per JDK: one docker maven container; builds e382db4fbc and its first parent (engine + test classes, no tests), then N interleaved rounds of
# ONLY Issue6125SnapshotBarrierAndCapTest on each (surefire:test, own JVM per run), per-run timeout 120 s; on timeout a jstack of the fork is
# saved (logs/hang-SHA-jdkJ-iI.jstack) and the run is counted as HANG. Result lines: results.tsv = jdk  commit(merge|parent)  round  verdict  seconds.
# Untimed: no timing claim comes out of this folder.
set -u
N=$1; shift
R=$HOME/repos/humemai/arcadedb-embedded-python; D=$R/.notes/bench/repros/close-hang-e382db4fbc-20261023; L=$D/logs; V=$HOME/build-scratch/close-hang; mkdir -p $V $L
M=$(git -C $R rev-parse e382db4fbc); P=$(git -C $R rev-parse $M^1)
for J in "$@"; do
  rm -rf $V/m-$J $V/p-$J $V/home-$J; mkdir -p $V/m-$J $V/p-$J $V/home-$J
  git -C $R archive $M | tar -x -C $V/m-$J; git -C $R archive $P | tar -x -C $V/p-$J
  cat > $V/inner-$J.sh <<INNER
#!/usr/bin/env bash
N=$N; J=$J; T=Issue6125SnapshotBarrierAndCapTest
MV="-B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true"
for w in m p; do
  ( cd /w/\$w && ./mvnw \$MV -DbuildNumber=x -pl engine -am test-compile -Dmaven.test.skip.exec=true > /out/build-\$w-jdk\$J.log 2>&1 ; echo "build \$w jdk\$J rc=\$?" >> /out/progress.txt )
done
for i in \$(seq 1 \$N); do
  for w in m p; do
    name=merge; [ \$w = p ] && name=parent
    cd /w/\$w; t0=\$(date +%s)
    ./mvnw \$MV -DbuildNumber=x -pl engine -am surefire:test -Dtest=\$T -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false > /out/run-\$name-jdk\$J-i\$i.log 2>&1 &
    mp=\$!; v=""
    while kill -0 \$mp 2>/dev/null; do
      el=\$(( \$(date +%s) - t0 ))
      if [ \$el -ge 120 ]; then
        fp=\$(jps -l | awk '/ForkedBooter/{print \$1}' | head -1)
        [ -n "\$fp" ] && jstack \$fp > /out/hang-\$name-jdk\$J-i\$i.jstack 2>&1
        kill -9 \$fp \$mp 2>/dev/null; wait \$mp 2>/dev/null; v=HANG; break
      fi
      sleep 1
    done
    if [ -z "\$v" ]; then wait \$mp; rc=\$?; if [ \$rc = 0 ] && grep -q "Tests run: 10, Failures: 0, Errors: 0" /out/run-\$name-jdk\$J-i\$i.log; then v=PASS; else v=FAIL_rc\$rc; fi; fi
    printf '%s\t%s\t%s\t%s\t%s\n' \$J \$name \$i \$v \$(( \$(date +%s) - t0 )) >> /out/results.tsv
    pkill -9 -f ForkedBooter 2>/dev/null
  done
done
echo "jdk\$J DONE" >> /out/progress.txt
INNER
  docker run --rm --name closehang-$J --cpuset-cpus 4,5,8-15 -m 5g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx2g" \
    -v $V/home-$J:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $V/m-$J:/w/m -v $V/p-$J:/w/p -v $L:/out -v $V/inner-$J.sh:/inner.sh:ro \
    maven:3.9-eclipse-temurin-$J nice -n 10 bash /inner.sh > $L/container-jdk$J.out 2>&1
  mv $L/results.tsv $L/results.tsv.tmp 2>/dev/null && mv $L/results.tsv.tmp $L/results.tsv
done
cp $L/results.tsv $D/results.tsv 2>/dev/null
touch $D/DONE

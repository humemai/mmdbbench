#!/usr/bin/env bash
# REMOVE WHEN: the verdict on #10585's vector-unit-tests failure is posted and README.md is final.
# usage: NEED_GB=7 JOB_MEM_GB=7 HEAVY_CPUS=4,5,8-15 bash ../../tools/quiet_build.sh bash rep.sh [ITERS]
# Runs Issue6772WriteBeforeSearchPrefixReuseTest on the head of ArcadeData/arcadedb#10585 (9fea0da076) and on its parent (3ff2a7ce14, main at the rebase point),
# JDK 21 (the CI JDK: Temurin 21.0.12), both at once in docker, 2 CPUs each (4,5 head; 8,9 base: never 6,7), N alternating rounds. Untimed: no timing claim comes out of this.
# Markers: logs/state, logs/results.tsv (round side tests failures errors seconds), logs/DONE.
set -u
R=$HOME/repos/humemai/arcadedb-embedded-python; D=$(cd "$(dirname "$0")" && pwd); L=$D/logs; V=$HOME/build-scratch/pr10585-vt; N=${1:-30}
HEAD=9fea0da076; BASE=3ff2a7ce14; mkdir -p $V $L; : > $L/state; : > $L/results.tsv; rm -f $L/DONE
st() { echo "$(date +%T) $*" >> $L/state; }
dk() { # NAME CPUS SRC HOME CMD...
  local NM=$1 CP=$2 SRC=$3 H=$4; shift 4
  docker run --rm --name $NM --cpuset-cpus $CP -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx1g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-21 nice -n 10 "$@"; }
MV="-B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true"
for s in head base; do
  sha=$HEAD; [ $s = base ] && sha=$BASE
  rm -rf $V/$s $V/home-$s; mkdir -p $V/$s $V/home-$s; git -C $R archive $(git -C $R rev-parse $sha) | tar -x -C $V/$s
done
st "compile head+base"
dk pr10585-c-head 4,5 $V/head $V/home-head ./mvnw $MV -DbuildNumber=$HEAD -q -pl engine -am test-compile > $L/compile-head.log 2>&1 &
dk pr10585-c-base 8,9 $V/base $V/home-base ./mvnw $MV -DbuildNumber=$BASE -q -pl engine -am test-compile > $L/compile-base.log 2>&1 &
wait; st "compiled; rounds start"
one() { # ROUND SIDE CPUS
  local i=$1 s=$2 cp=$3 t0=$(date +%s); rm -rf $V/$s/engine/target/surefire-reports
  dk pr10585-r-$s $cp $V/$s $V/home-$s ./mvnw $MV -DbuildNumber=x -pl engine test -Dtest=Issue6772WriteBeforeSearchPrefixReuseTest -Dgroups=vector -Dsurefire.failIfNoSpecifiedTests=false > $L/round-$i-$s.log 2>&1
  local x=$V/$s/engine/target/surefire-reports/TEST-com.arcadedb.index.vector.Issue6772WriteBeforeSearchPrefixReuseTest.xml
  if [ -f $x ]; then cp $x $L/round-$i-$s.xml
    python3 -I -c 'import re,sys;t=open(sys.argv[1]).read();m=re.search(r"<testsuite [^>]*",t).group(0);g=lambda k:re.search(k+r"=\"([^\"]*)\"",m).group(1);print(sys.argv[2],sys.argv[3],g("tests"),g("failures"),g("errors"),g("time"),sep="\t")' $x $i $s >> $L/results.tsv
  else printf '%s\t%s\tNOXML\t-\t-\t%s\n' $i $s $(( $(date +%s) - t0 )) >> $L/results.tsv; fi; }
for i in $(seq 1 $N); do
  one $i head 4,5 & one $i base 8,9 & wait; st "round $i done: $(tail -2 $L/results.tsv | tr '\n' ' ')"
done
touch $L/DONE; st "ALL DONE"

#!/usr/bin/env bash
# PRIVATE research (security-reload-20261024). usage: job.sh LABEL REV ; run behind quiet_build.sh (NEED_GB=8). Untimed; no timing claim.
set -u
LABEL=$1; REV=$2; R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/security-reload-20261024; L=$N/logs; V=$HOME/build-scratch/secrace
mkdir -p $V $L; CPUS=4,5,8-15
state() { echo "$(date +%T) $*" >> $L/$LABEL.state; }
: > $L/$LABEL.state
FULL=$(git -C $R rev-parse $REV); SRC=$V/src-$LABEL; H=$V/home-$LABEL; rm -rf $SRC $H; mkdir -p $SRC $H; git -C $R archive $FULL | tar -x -C $SRC
cp $N/SecurityReloadRaceIT.java $SRC/server/src/test/java/com/arcadedb/server/security/
state "tree $FULL extracted"
run() { # name, then extra mvn args
  local name=$1; shift
  docker run --rm --name secrace-$LABEL --cpuset-cpus $CPUS -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-21 nice -n 10 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -pl server -am verify \
    -DskipTests -Pintegration -Dfailsafe.failIfNoSpecifiedTests=false -Dsurefire.timeout=1800 -Dfailsafe.timeout=1800 -Dmaven.test.failure.ignore=true "$@" > $L/$LABEL-$name.log 2>&1
  state "$name rc=$?: $(grep -E 'Tests run:.*in com' $L/$LABEL-$name.log | sed 's/^\[[A-Z]*\] //' | tr '\n' '|')"
  for x in $SRC/server/target/failsafe-reports/TEST-*.xml; do [ -f "$x" ] && cp "$x" $L/$LABEL-$name-$(basename $x); done
  rm -rf $SRC/server/target/failsafe-reports
}
run race -Dit.test=SecurityReloadRaceIT -Dfailsafe.reportsDirectory=$SRC/server/target/failsafe-reports
run spi-default -Dit.test=ServerProfilingIT
run spi-methodname -Dit.test=ServerProfilingIT -Djunit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer\$MethodName
for s in 1 2 3; do run spi-random$s -Dit.test=ServerProfilingIT -Djunit.jupiter.testmethod.order.default=org.junit.jupiter.api.MethodOrderer\$Random -Djunit.jupiter.execution.order.random.seed=$s; done
rm -rf $SRC
state "ALL DONE"; touch $L/$LABEL.done

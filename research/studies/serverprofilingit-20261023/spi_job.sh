#!/usr/bin/env bash
# REMOVE WHEN: the ServerProfilingIT red on main/#10585 (2026-10-23) is explained and reported.
# usage: spi_job.sh LABEL REV   (REV = commit, or "merge:A:B" for the tree of git merge-tree A B); run behind tools/quiet_build.sh (NEED_GB=8).
# Runs only ServerProfilingIT (failsafe) of the server module + deps, JDK 21 docker maven, REPS times. Untimed: no timing claim comes out of this. Cores 6,7 never used.
set -u
LABEL=$1; REV=$2; R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/serverprofilingit-20261023; L=$N/logs; V=$HOME/build-scratch/spi
mkdir -p $V $L; REPS=${REPS:-2}; CPUS=4,5,8-15
state() { echo "$(date +%T) $*" >> $L/$LABEL.state; }
: > $L/$LABEL.state
case $REV in merge:*) A=${REV#merge:}; B=${A#*:}; A=${A%%:*}; TREE=$(git -C $R merge-tree --write-tree $(git -C $R rev-parse $A) $(git -C $R rev-parse $B)) || { state "merge conflict"; touch $L/$LABEL.done; exit 1; }; TREE=$(echo "$TREE" | head -1); FULL=$TREE ;;
  *) FULL=$(git -C $R rev-parse $REV) ;; esac
SRC=$V/src-$LABEL; H=$V/home-$LABEL; rm -rf $SRC $H; mkdir -p $SRC $H; git -C $R archive $FULL | tar -x -C $SRC
state "tree $FULL extracted"
for i in $(seq 1 $REPS); do
  state "run $i start"
  docker run --rm --name spi-$LABEL --cpuset-cpus $CPUS -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-21 nice -n 10 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -pl server -am verify \
    -DskipTests -Pintegration -Dit.test=ServerProfilingIT -Dfailsafe.failIfNoSpecifiedTests=false \
    -Dsurefire.timeout=1800 -Dfailsafe.timeout=1800 -Dmaven.test.failure.ignore=true > $L/$LABEL-run$i.log 2>&1
  rc=$?
  grep -E "Tests run:.*ServerProfilingIT|Tests run: [0-9]+, Failures" $L/$LABEL-run$i.log | sed 's/^\[[A-Z]*\] //' | tail -3 > $L/$LABEL-run$i.summary
  state "run $i rc=$rc: $(cat $L/$LABEL-run$i.summary | tr '\n' '|')"
  # 2026-10-23: the first pass ran no test at all ("Tests are skipped": failsafe is bound in the integration profile, as in CI's
  # integration-tests job) and still reported rc=0; a run without the ServerProfilingIT line now stops the job
  grep -q "ServerProfilingIT" $L/$LABEL-run$i.summary || { state "EMPTY RUN: no ServerProfilingIT result in run $i"; touch $L/$LABEL.done; exit 4; }
done
rm -rf $SRC
state "ALL DONE"; touch $L/$LABEL.done

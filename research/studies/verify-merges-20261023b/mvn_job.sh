#!/usr/bin/env bash
# REMOVE WHEN: the merges #10627 04cfdd9693, #10630 486af00a9f, #10631 e1aa2ba9b0 are verified, commented, and the inbox acked.
# usage: mvn_job.sh STEP...   (behind tools/quiet_build.sh, NEED_GB=6 JOB_MEM_GB=7 HEAVY_CPUS=4,5,8-15). STEP = SHA10:JDK:KIND
#   KIND dist = `-pl package,<module> -am package` with the PR's tests (-Dtest=...), JDK 21 build, keeps the full distribution (tar.gz extracted to ~/build-scratch/vmb/dist-SHA10),
#               the studio jar and the studio build log (the npm test run: the licence gate); KIND test = `-pl <module> -am package` with the PR's tests only (JDK 25).
# Untimed. Cores 6-7 are never used.
set -u
R=$HOME/repos/humemai/arcadedb-embedded-python; N=$R/.notes/bench/repros/verify-merges-20261023b; L=$N/logs; V=$HOME/build-scratch/vmb; mkdir -p $V $L
CPUS=4,5,8-15; MV="-B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true"
dk() { local J=$1 NM=$2 H=$3 SRC=$4; shift 4
  docker run --rm --name $NM --cpuset-cpus $CPUS -m 7g --user "$(id -u):$(id -g)" -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" -v $H:/tmp/h -v $HOME/.m2:/tmp/h/.m2 -v $SRC:/src -w /src \
    maven:3.9-eclipse-temurin-$J nice -n 10 "$@"; }
for STEP in "$@"; do
  S=${STEP%%:*}; r=${STEP#*:}; J=${r%%:*}; K=${r#*:}; FULL=$(git -C $R rev-parse $S) || continue
  case $S in
    3ff2a7c*|04cfdd9693) PL=package; T='NoSuchTestOnPurpose' ;;      # studio: the frontend unit tests (npm test, incl. the licence gate of the PR) run in the studio module build
    486af00a9f) PL=package,server; T='Issue10573OpenApiNativeReflectionTest,*OpenApi*Test'; [ $K = test ] && PL=server ;;
    e1aa2ba9b0) PL=package,mongodbw; T='Issue10562MongoReplacedDatabaseTest,Issue10553MongoHeldDatabaseTest,*Mongo*Test'; [ $K = test ] && PL=mongodbw ;;
  esac
  ST=$L/$S-jdk$J-$K.state; : > $ST; SRC=$V/src-$S-$J-$K; rm -rf $SRC $V/home-$S-$J-$K; mkdir -p $SRC $V/home-$S-$J-$K; git -C $R archive $FULL | tar -x -C $SRC
  echo "$(date +%T) start $STEP modules $PL tests $T" >> $ST
  dk $J vmb-$S-$J-$K $V/home-$S-$J-$K $SRC ./mvnw $MV -DbuildNumber=$FULL -pl $PL -am package -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dsurefire.timeout=1500 -Dtest="$T" > $L/build-$S-jdk$J-$K.log 2>&1
  rc=$?; echo "$(date +%T) rc=$rc" >> $ST
  grep -E "Tests run:.*in com\.arcadedb|Tests run: [0-9]+, Failures|BUILD|ERROR\]" $L/build-$S-jdk$J-$K.log | sed 's/^\[[A-Z]*\] //' | tail -40 > $L/tests-$S-jdk$J-$K.txt
  if [ $K = dist ]; then
    mkdir -p $V/jar-$S; cp $(ls $SRC/studio/target/arcadedb-studio-*.jar | grep -vE 'sources|tests|javadoc' | head -1) $V/jar-$S/ 2>>$ST
    cp $L/build-$S-jdk$J-$K.log $V/jar-$S/build.log
    TG=$(ls $SRC/package/target/arcadedb-*.tar.gz 2>/dev/null | grep -vE 'minimal|headless|base' | head -1)
    if [ -n "$TG" ]; then rm -rf $V/dist-$S; mkdir -p $V/dist-$S; tar -xzf $TG -C $V/dist-$S --strip-components=1; echo "$(date +%T) dist ok $(basename $TG)" >> $ST; else echo "$(date +%T) NO DIST" >> $ST; fi
  fi
  rm -rf $SRC $V/home-$S-$J-$K; echo "$(date +%T) done" >> $ST
done
touch $L/mvn-$$.done

#!/usr/bin/env bash
# engine-build.sh MODE: docker maven on a git archive of the fix worktree (model: tools/sync-build-test.sh). MODE = pkg | targeted | full.
# pkg: package the engine jar and make work/after-lib = the baseline lib dir with that engine jar swapped in.
set -uo pipefail
MODE=$1; WT=$BUILD_SCRATCH/wt-pq-reopen; N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-reopen-fastpath-20261022
SHA=$(git -C "$WT" rev-parse HEAD); S=${SHA:0:10}; B=$HOME/build-scratch/pqreopen-$S; SRC=$B/src; mkdir -p "$B/home"
if [ ! -d "$SRC/engine" ]; then rm -rf "$SRC"; mkdir -p "$SRC"; git -C "$WT" archive "$SHA" | tar -x -C "$SRC"; fi
LOG=$B/$MODE.log; : > "$LOG"; echo "== $(date +%T) $MODE of $S" | tee -a "$LOG"
case $MODE in
  pkg) ARGS="-DskipTests -pl engine -am package" ;;
  targeted) ARGS="-pl engine -am test -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dtest=Issue10568*,Issue8852*,Issue7842*,Issue9917*,Issue10514*,Issue10021*,Issue5748*,LSMVectorIndexOrdinalMapFileTest,LSMVectorIndexGraphManifestTest,LSMVectorIndexPersistenceTest,LSMVectorIndexQuantizationComprehensiveTest,*PQ*,*Pq*,*Product*,*Reopen*" ;;
  full) ARGS="-pl engine -am test -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dtest=com.arcadedb.index.vector.*Test" ;;
esac
docker run --rm --name pqreopen-$MODE-$S --cpuset-cpus 4-15 -m 12g --user "$(id -u):$(id -g)" -e HOME=/tmp/h \
  -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx6g" -v "$B/home":/tmp/h -v "$HOME/.m2":/tmp/h/.m2 -v "$SRC":/src -w /src \
  maven:3.9-eclipse-temurin-21 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -DbuildNumber="$SHA" $ARGS >> "$LOG" 2>&1
rc=$?
grep -E "Tests run:.*Fail|BUILD|ERROR\]" "$LOG" | tail -25 | tee -a "$LOG.summary"
if [ "$MODE" = pkg ] && [ $rc -eq 0 ]; then
  rm -rf "$N/work/after-lib"; cp -a "$HOME/build-scratch/jars-564fcc964f/arcadedb-lib" "$N/work/after-lib"
  rm -f "$N/work/after-lib"/arcadedb-engine-*.jar; cp "$SRC"/engine/target/arcadedb-engine-*-SNAPSHOT.jar "$N/work/after-lib/"
  ls -l "$N/work/after-lib"/arcadedb-engine-*.jar
fi
echo "== $(date +%T) $MODE-DONE rc=$rc sha=$SHA" | tee -a "$LOG"

#!/usr/bin/env bash
# engine-build.sh: docker maven on a git archive of the fix worktree: package the engine jar running only the targeted tests,
# then make work/after-lib = the baseline lib dir with the fixed engine jar, then run the probe suite on it (all in one quiet_build job).
set -uo pipefail
WT=$BUILD_SCRATCH/wt-freespace; N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/bucket-freespace-20261022
SHA=$(git -C "$WT" rev-parse HEAD); S=${SHA:0:10}; B=$HOME/build-scratch/freespace-$S; SRC=$B/src; mkdir -p "$B/home"
rm -rf "$SRC"; mkdir -p "$SRC"; git -C "$WT" archive "$SHA" | tar -x -C "$SRC"
LOG=$N/build-$S.log; : > "$LOG"; echo "== $(date +%T) build+tests of $S" | tee -a "$LOG"
TESTS='BucketPackedScanTest,com.arcadedb.engine.*Test,*Delete*Test,*Insert*Test,*Crash*Test,*Recover*Test,*Rollback*Test,*Reopen*Test,*ConcurrentBucket*Test,*Wal*Test,*WAL*Test,*Transaction*Test'
docker run --rm --name freespace-build-$S --cpuset-cpus 4-15 -m 8g --user "$(id -u):$(id -g)" -e HOME=/tmp/h \
  -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx4g" -v "$B/home":/tmp/h -v "$HOME/.m2":/tmp/h/.m2 -v "$SRC":/src -w /src \
  maven:3.9-eclipse-temurin-21 ./mvnw -B -Dmaven.javadoc.skip=true -Dmaven.buildNumber.skip=true -DbuildNumber="$SHA" \
  -pl engine -am package -Dsurefire.failIfNoSpecifiedTests=false -DfailIfNoTests=false -Dtest="$TESTS" >> "$LOG" 2>&1
rc=$?
grep -E "Tests run:|BUILD|ERROR\]" "$LOG" | tail -25 > "$N/build-$S.summary"; cat "$N/build-$S.summary"
echo "== $(date +%T) build rc=$rc"
if [ $rc -eq 0 ]; then
  rm -rf "$B/after-lib"; cp -a "$HOME/build-scratch/jars-564fcc964f/arcadedb-lib" "$B/after-lib"
  rm -f "$B/after-lib"/arcadedb-engine-*.jar; cp "$SRC"/engine/target/arcadedb-engine-*-SNAPSHOT.jar "$B/after-lib/"
  bash "$N/probe-suite.sh" "fix-$S" "$B/after-lib"
fi
echo "== $(date +%T) DONE rc=$rc sha=$SHA"

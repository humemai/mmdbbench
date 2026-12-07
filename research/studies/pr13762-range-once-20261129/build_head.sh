#!/usr/bin/env bash
# REMOVE WHEN: ArcadeData/arcadedb#13762 is closed. Engine library for the PR head, with the recipe of
# ../regression-sweep-7b587f73bf-laptop-20261128-full/build.sh (docker maven, -pl engine -am package -DskipTests, same template
# library as the base arm), but cores 8-15, nice inside the container, and nothing deleted. Run through tools/quiet_build.sh.
set -eu
FULL=99587e82134e357246c0ff6be69f5731c1b16c6c
S=${FULL:0:10}
REPO=$HOME/repos/humemai/arcadedb
B=$HOME/build-scratch
W=$B/wt-tb-$S
LOG=$B/tb-build-$S.log
L=$B/tb-lib/$S
T=$B/tb-lib/$S.tmp
TEMPLATE_LIB=$B/jars-964f2838e1/arcadedb-lib
flock -n "$B/laptop-timed.lock" true || { echo "a timed run holds the lock: not building"; exit 75; }
[ -e "$L" ] && { echo "$L exists already"; exit 0; }
[ -e "$T" ] && { echo "$T exists already: look at it first"; exit 1; }
[ -d "$W" ] || git -C "$REPO" worktree add --detach "$W" "$FULL" > /dev/null
[ "$(git -C "$W" rev-parse HEAD)" = "$FULL" ] || { echo "worktree $W is not at $FULL"; exit 1; }
G=$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)
echo "$(date +%T) build $S"
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 8-15 -m 6g --memory-swap 6g -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" \
  -v "$HOME/.m2:/tmp/h/.m2" -v "$W:$W" -v "$G:$G" -w "$W" maven:3.9-eclipse-temurin-21 nice -n 10 ./mvnw -q -B -DskipTests -Dmaven.buildNumber.skip=true -DbuildNumber="$FULL" -pl engine -am package > "$LOG" 2>&1 || { echo "BUILD FAILED $S"; tail -20 "$LOG"; exit 1; }
J=$(ls "$W"/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1)
[ -n "$J" ] || { echo "no engine jar for $S"; exit 1; }
BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber')
case "$BN" in *"$FULL"*) ;; *) echo "engine jar stamp '$BN' does not name $FULL"; exit 1;; esac
E=$(ls "$TEMPLATE_LIB"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)
[ -n "$E" ] || { echo "no engine jar in the template library"; exit 1; }
mkdir -p "$T/arcadedb-lib"
for f in "$TEMPLATE_LIB"/*; do
  [ "$f" = "$E" ] || cp -al "$f" "$T/arcadedb-lib/"
done
cp "$J" "$T/arcadedb-lib/$(basename "$E")"
echo "commit $FULL; template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64)" > "$T/BUILD-INFO.txt"
mv "$T" "$L"
cat "$L/BUILD-INFO.txt"
echo "BUILT $S ($BN)"

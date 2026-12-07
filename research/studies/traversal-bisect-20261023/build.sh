#!/usr/bin/env bash
# REMOVE WHEN: the traversecost regression of mini stage qMA04 is bisected, filed and verified.
# build.sh SHA10: engine jar of one commit, then a library dir for run1.sh. Run it ONLY through tools/quiet_build.sh (one build per job):
#   NEED_GB=7 JOB_MEM_GB=8 bash ../../tools/quiet_build.sh bash build.sh 6c6d05d406
# NEED_GB 7 = the Maven container's own cap (-m 6g, MAVEN_OPTS -Xmx3g, off cores 6-7 and the P-cores: --cpuset-cpus 8-13) plus 1 GB for git and the docker client.
# Output: worktree ~/build-scratch/wt-tb-SHA, log ~/build-scratch/tb-build-SHA.log, library ~/build-scratch/tb-lib/SHA/arcadedb-lib (hard links to the template, only the engine jar is new).
# Same recipe as $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/tools/build-engine.sh (docker maven:3.9-eclipse-temurin-21, ./mvnw -pl engine -am package -DskipTests). Nothing here times anything.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
S=${1:?sha10}; W=$HOME/build-scratch/wt-tb-$S; LOG=$HOME/build-scratch/tb-build-$S.log; L=$LIBROOT/$S/arcadedb-lib
[ -d "$L" ] && { echo "tb-lib $S exists: $(sha256sum "$L"/arcadedb-engine-*.jar | cut -c1-16)"; exit 0; }
FULL=$(git -C "$REPO" rev-parse --verify "$S^{commit}")
[ -d "$W" ] || git -C "$REPO" worktree add --detach "$W" "$FULL" >/dev/null
[ "$(git -C "$W" rev-parse HEAD)" = "$FULL" ] || { echo "worktree $W is not at $FULL"; exit 1; }
G=$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 8-13 -m 6g --memory-swap 6g -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" \
  -v "$HOME/.m2:/tmp/h/.m2" -v "$W:$W" -v "$G:$G" -w "$W" maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > "$LOG" 2>&1 || { echo "BUILD FAILED $S"; tail -8 "$LOG"; exit 1; }
J=$(ls "$W"/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1); [ -n "$J" ] || { echo "no engine jar for $S"; exit 1; }
BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true); case "$BN" in *"$FULL"*) ;; *) echo "engine jar stamp '$BN' does not name $FULL"; exit 1;; esac
[ -d "$TEMPLATE_LIB" ] || { echo "no template lib $TEMPLATE_LIB"; exit 1; }
T=$LIBROOT/$S.tmp; rm -rf "$T"; mkdir -p "$T/arcadedb-lib"; cp -al "$TEMPLATE_LIB/." "$T/arcadedb-lib/"
E1=$(ls "$T"/arcadedb-lib/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1); rm -f "$E1"; cp "$J" "$(dirname "$E1")/$(basename "$E1")"
echo "commit $FULL; template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64)" > "$T/BUILD-INFO.txt"; mv "$T" "$LIBROOT/$S"
echo "BUILT $S ($BN) $(cat "$LIBROOT/$S/BUILD-INFO.txt")"

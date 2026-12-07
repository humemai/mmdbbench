#!/usr/bin/env bash
# REMOVE WHEN: regression-watch is retired (README in ../../regression-watch). build.sh SHA10: engine jar of one upstream commit -> library dir ~/build-scratch/tb-lib/SHA10/arcadedb-lib
# (the newest CI library with its engine jar replaced). Fallback of jars.sh when no CI jars exist. Run it ONLY through tools/quiet_build.sh:  NEED_GB=7 JOB_MEM_GB=8 bash quiet_build.sh bash build.sh SHA10
# -Dmaven.buildNumber.skip=true -DbuildNumber=$FULL as verify-merges vm_job.sh does: the plugin read another commit (5e86bed6d8 for 7a258492fe, 2026-10-23) inside the worktree-in-docker. Same recipe as repros/traversal-bisect-20261023/build.sh (docker maven:3.9-eclipse-temurin-21, ./mvnw -pl engine -am package -DskipTests, Maven on cores 8-13, 6 GB cap).
set -eu
# 2026-11-29 gav triage copy: only these two lines differ (own library, worktree and log paths under ~/build-scratch/gavtriage-*; engine repository).
REPO=${RW_REPO:-$HOME/repos/humemai/arcadedb}; LIBROOT=$HOME/build-scratch/gavtriage-lib
S=${1:?sha10}; W=$HOME/build-scratch/gavtriage-wt-$S; LOG=$HOME/build-scratch/gavtriage-build-$S.log; L=$LIBROOT/$S/arcadedb-lib
[ -d "$L" ] && { echo "tb-lib $S exists"; exit 0; }
TEMPLATE_LIB=${TEMPLATE_LIB:-$(ls -dt "$HOME"/build-scratch/jars-*/arcadedb-lib 2>/dev/null | head -1)}; [ -d "$TEMPLATE_LIB" ] || { echo "no template lib"; exit 1; }
FULL=$(git -C "$REPO" rev-parse --verify "$S^{commit}")
[ -d "$W" ] || git -C "$REPO" worktree add --detach "$W" "$FULL" >/dev/null
[ "$(git -C "$W" rev-parse HEAD)" = "$FULL" ] || { echo "worktree $W is not at $FULL"; exit 1; }
G=$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 8-13 -m 6g --memory-swap 6g -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" \
  -v "$HOME/.m2:/tmp/h/.m2" -v "$W:$W" -v "$G:$G" -w "$W" maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -Dmaven.buildNumber.skip=true -DbuildNumber="$FULL" -pl engine -am package > "$LOG" 2>&1 || { echo "BUILD FAILED $S"; tail -8 "$LOG"; exit 1; }
J=$(ls "$W"/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1); [ -n "$J" ] || { echo "no engine jar for $S"; exit 1; }
BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true); case "$BN" in *"$FULL"*) ;; *) echo "engine jar stamp '$BN' does not name $FULL"; exit 1;; esac
T=$LIBROOT/$S.tmp; rm -rf "$T"; mkdir -p "$T/arcadedb-lib"; cp -al "$TEMPLATE_LIB/." "$T/arcadedb-lib/"
E1=$(ls "$T"/arcadedb-lib/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1); rm -f "$E1"; cp "$J" "$(dirname "$E1")/$(basename "$E1")"
echo "commit $FULL; template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64)" > "$T/BUILD-INFO.txt"; mv "$T" "$LIBROOT/$S"
echo "BUILT $S ($BN)"

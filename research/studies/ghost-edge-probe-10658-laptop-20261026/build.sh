#!/usr/bin/env bash
# REMOVE WHEN: the ghost-edge-probe-10658-laptop study is finished (README in this folder).
# build.sh A|B: the engine jar of arm A (upstream main 9b7cd9a5eb) or arm B (the same commit + probe-off.patch, a LOCAL THROWAWAY: never committed, never pushed), then a library dir for run1.sh.
# Run it ONLY through tools/quiet_build.sh (one job; A then B in one job is fine):
#   NEED_GB=7 JOB_MEM_GB=8 HEAVY_CPUS=8-13 bash ../../tools/quiet_build.sh bash -c 'bash build.sh A && bash build.sh B'
# Output: worktrees (env.sh WT_A, WT_B), logs ~/build-scratch/gp-build-<ARM>.log, library $LIBROOT/<ARM>/arcadedb-lib (hard links to TEMPLATE_LIB, only the engine jar is new).
# Same recipe as 10704-fix-ab-laptop-20261025/build.sh (docker maven:3.9-eclipse-temurin-21, ./mvnw -pl engine -am package -DskipTests). Nothing here times anything.
set -eu
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
ARM=${1:?A|B}; case $ARM in A) W=$WT_A;; B) W=$WT_B;; *) echo "arm A|B"; exit 2;; esac
LOG=$HOME/build-scratch/gp-build-$ARM.log; L=$LIBROOT/$ARM/arcadedb-lib
[ -d "$L" ] && { echo "gp-lib $ARM exists: $(sha256sum "$(engine_jar "$L")" | cut -c1-16)"; exit 0; }
FULL=$(git -C "$REPO" rev-parse --verify "$MAIN_SHA^{commit}"); [ "$FULL" = "$FULL_SHA" ] || { echo "MAIN_SHA resolves to $FULL, not $FULL_SHA"; exit 1; }
[ -d "$W" ] || git -C "$REPO" worktree add --detach "$W" "$FULL" > /dev/null
[ "$(git -C "$W" rev-parse HEAD)" = "$FULL" ] || { echo "worktree $W is not at $FULL"; exit 1; }
if [ "$ARM" = B ]; then
  if git -C "$W" apply --check "$H/probe-off.patch" 2> /dev/null; then git -C "$W" apply "$H/probe-off.patch"
  else git -C "$W" apply --check -R "$H/probe-off.patch" 2> /dev/null || { echo "worktree $W is neither clean nor patched with probe-off.patch"; exit 1; }; fi
  [ "$(git -C "$W" diff | sha256sum | cut -c1-64)" = "$(sha256sum < "$H/probe-off.patch" | cut -c1-64)" ] || { echo "the worktree's diff is not probe-off.patch"; exit 1; }
else
  [ -z "$(git -C "$W" status --porcelain --untracked-files=no)" ] || { echo "worktree $W (arm A) is not clean"; exit 1; }
fi
G=$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 8-13 -m 6g --memory-swap 6g -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" \
  -v "$HOME/.m2:/tmp/h/.m2" -v "$W:$W" -v "$G:$G" -w "$W" maven:3.9-eclipse-temurin-21 ./mvnw -q -B -DskipTests -pl engine -am package > "$LOG" 2>&1 || { echo "BUILD FAILED $ARM"; tail -8 "$LOG"; exit 1; }
J=$(ls "$W"/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1); [ -n "$J" ] || { echo "no engine jar for $ARM"; exit 1; }
BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true); case "$BN" in *"$FULL"*) ;; *) echo "engine jar stamp '$BN' does not name $FULL"; exit 1;; esac
[ -d "$TEMPLATE_LIB" ] || { echo "no template lib $TEMPLATE_LIB"; exit 1; }
T=$LIBROOT/$ARM.tmp; rm -rf "$T"; mkdir -p "$T/arcadedb-lib"; cp -al "$TEMPLATE_LIB/." "$T/arcadedb-lib/"
E1=$(ls "$T"/arcadedb-lib/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1); rm -f "$E1"; cp "$J" "$(dirname "$E1")/$(basename "$E1")"
echo "arm $ARM commit $FULL; patch $( [ "$ARM" = B ] && sha256sum < "$H/probe-off.patch" | cut -c1-64 || echo none); template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64)" > "$T/BUILD-INFO.txt"; mv "$T" "$LIBROOT/$ARM"
echo "BUILT $ARM ($BN) $(cat "$LIBROOT/$ARM/BUILD-INFO.txt")"

#!/usr/bin/env bash
# REMOVE WHEN: the 26.12.1 pre-release regression triage is closed. build_arms.sh: build the engine library of every arm in arms.tsv
# whose library dir is missing (the arms under ~/build-scratch/rwbisect/lib), then write arms.lock (label, commit, engine jar sha256)
# for run_ab.sh to check. Untimed. The recipe of the sweep's build.sh, changed only in: the clone (~/repos/humemai/arcadedb, origin =
# ArcadeData, fetch only), worktrees and libraries under ~/build-scratch/rwbisect, Maven on cores 12-15 (never 4-11), template fixed to
# jars-964f2838e1 (the template of every tb-lib arm). Run it only under the heavy and timed locks:
#   flock ~/build-scratch/heavy-$((RANDOM % 2)).lock flock -s -w 600 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash build_arms.sh
# Exit 0 = every library present and arms.lock written; 1 = a build failed (log in ~/build-scratch/rwbisect/build-SHA10.log) or a library is missing.
# RWB_PINS_ONLY=1: build nothing (no lock needed), only write arms.lock for the libraries present (a dry run on the existing arms).
set -eu
H=$(cd "$(dirname "$0")" && pwd)
REPO=$HOME/repos/humemai/arcadedb; BS=$HOME/build-scratch/rwbisect; TEMPLATE_LIB=$HOME/build-scratch/jars-964f2838e1/arcadedb-lib
[ -d "$TEMPLATE_LIB" ] || { echo "no template lib $TEMPLATE_LIB"; exit 1; }
mkdir -p "$BS/lib"
build() { # build FULL LIBDIR
  local FULL=$1 L=$2 S=${1:0:10} W=$BS/wt-${1:0:10} LOG=$BS/build-${1:0:10}.log G J BN T E1
  [ -d "$L" ] && { echo "library $S exists"; return 0; }
  case $L in "$BS"/lib/*) ;; *) echo "library $L of $S is missing and is not under $BS/lib: not built here"; return 1;; esac
  git -C "$REPO" cat-file -e "$FULL^{commit}" 2>/dev/null || { echo "commit $FULL not in $REPO (git -C $REPO fetch origin main)"; return 1; }
  [ -d "$W" ] || git -C "$REPO" worktree add --detach "$W" "$FULL" > /dev/null
  [ "$(git -C "$W" rev-parse HEAD)" = "$FULL" ] || { echo "worktree $W is not at $FULL"; return 1; }
  G=$(git -C "$W" rev-parse --path-format=absolute --git-common-dir)
  echo "$(date +%T) building $S"
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 6g --memory-swap 6g -e HOME=/tmp/h -e MAVEN_OPTS="-Duser.home=/tmp/h -Xmx3g" \
    -v "$HOME/.m2:/tmp/h/.m2" -v "$W:$W" -v "$G:$G" -w "$W" maven:3.9-eclipse-temurin-21 \
    ./mvnw -q -B -DskipTests -Dmaven.buildNumber.skip=true -DbuildNumber="$FULL" -pl engine -am package > "$LOG" 2>&1 || { echo "BUILD FAILED $S"; tail -8 "$LOG"; return 1; }
  J=$(ls "$W"/engine/target/arcadedb-engine-*.jar | grep -vE 'sources|tests|javadoc' | head -1); [ -n "$J" ] || { echo "no engine jar for $S"; return 1; }
  BN=$(unzip -p "$J" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true)
  case "$BN" in *"$FULL"*) ;; *) echo "engine jar stamp '$BN' does not name $FULL"; return 1;; esac
  T=$BS/lib/$S.tmp; rm -rf "$T"; mkdir -p "$T/arcadedb-lib"; cp -al "$TEMPLATE_LIB/." "$T/arcadedb-lib/"
  E1=$(ls "$T"/arcadedb-lib/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1); rm -f "$E1"; cp "$J" "$(dirname "$E1")/$(basename "$E1")"
  echo "commit $FULL; template $TEMPLATE_LIB; engine jar sha256 $(sha256sum "$J" | cut -c1-64)" > "$T/BUILD-INFO.txt"; mv "$T" "$BS/lib/$S"
  git -C "$REPO" worktree remove --force "$W"   # the library holds the jar; the worktree is 1+ GB
  echo "$(date +%T) BUILT $S ($BN)"
}
rc=0
while IFS=$'\t' read -r label full lib _pos _why; do
  case $label in ''|'#'*) continue;; esac
  if [ -n "${RWB_PINS_ONLY:-}" ]; then [ -d "${lib//\$HOME/$HOME}" ] || rc=1; else build "$full" "${lib//\$HOME/$HOME}" || rc=1; fi
done < "$H/arms.tsv"
# the pins of every library present (label, commit, engine jar sha256); BUILD-INFO must name the same commit and the template. A missing library
# gets no line (run_ab.sh refuses an arm without one), and the exit status stays 1
: > "$H/arms.lock.new"
while IFS=$'\t' read -r label full lib _pos _why; do
  case $label in ''|'#'*) continue;; esac
  L=${lib//\$HOME/$HOME}; [ -d "$L" ] || { echo "no library for $label: no pin"; continue; }
  E=$(ls "$L"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1)
  grep -q "commit $full" "$(dirname "$L")/BUILD-INFO.txt" || { echo "BUILD-INFO of $label does not name $full"; exit 1; }
  grep -q "template $TEMPLATE_LIB" "$(dirname "$L")/BUILD-INFO.txt" || { echo "library of $label was not built on $TEMPLATE_LIB"; exit 1; }
  printf '%s\t%s\t%s\n' "$label" "$full" "$(sha256sum "$E" | cut -c1-64)" >> "$H/arms.lock.new"
done < "$H/arms.tsv"
mv "$H/arms.lock.new" "$H/arms.lock"
echo "arms.lock written ($(wc -l < "$H/arms.lock") arms)"
exit "$rc"

#!/usr/bin/env bash
# Engine libraries for the verification of ArcadeData/arcadedb#11367 (2026-11-12): the merge commit of PR 11441 (fix) and its parent (pre), shas in
# common.sh, built by the workflow build-engine-jars.yml of humemai/arcadedb-embedded-python on a standard GitHub runner (up to 45 min each), filed by
# repros/fetch-jars.sh as ~/build-scratch/jars-<sha10>/ (BUILD-INFO.txt beside arcadedb-lib/). Copy of repros/ddl-floor-pr11521-20261112/jars_ci.sh
# with the two arms renamed.
# The CI path of repros/verify-wave-20261028/jars.sh WITHOUT its local-build fallback: that fallback calls quiet_build, and this script already runs
# inside one (a queue line), so a nested call could wait for the slot its own parent holds. If CI fails the line fails (.fail marker): build locally
# with jars.sh outside the queue, then delete the .fail marker of this line. Fallback for the control only: jars-77dc93d5b3 (CI build of an ancestor
# of both, without the fix: Statement.java has no settingName) is already on disk; use it by editing PRE10/PRE_FULL in common.sh (and nowhere else).
# Staggered by 150 s so each fetch picks up its own run. Reads GitHub through gh (about 100 calls in all); posts nothing upstream.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/common.sh"
R=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros
REPO=humemai/arcadedb-embedded-python
declare -A FULL=([$FIX10]=$FIX_FULL [$PRE10]=$PRE_FULL)
have() { [ -d "$B/jars-$1/arcadedb-lib" ] && grep -q "${FULL[$1]}" "$B/jars-$1/BUILD-INFO.txt" 2> /dev/null; }
fetch() {
  local s=$1 t run
  exec 9> "$B/.jars-$s.lock"
  flock -w 5400 9 || { echo "lock for $s not obtained in 90 min"; return 1; }
  have "$s" && { echo "$s: library present"; return 0; }
  t=$(date -u +%FT%TZ)
  gh workflow run build-engine-jars.yml -R "$REPO" -f repository=ArcadeData/arcadedb -f ref="${FULL[$s]}" -f exclude-ha-raft-shaded=true \
    || { echo "$s: workflow dispatch failed"; return 1; }
  run=
  for _ in 1 2 3 4 5 6; do
    sleep 20
    run=$(gh run list -R "$REPO" --workflow build-engine-jars.yml --limit 5 --json databaseId,createdAt \
      --jq "[.[] | select(.createdAt >= \"$t\")] | last | .databaseId // empty")
    [ -n "$run" ] && break
  done
  [ -n "$run" ] || { echo "$s: no run found after dispatch"; return 1; }
  echo "$s: run $run"
  timeout 2700 "$R/fetch-jars.sh" "$run"
  have "$s"
}
( fetch "$FIX10" ) &
p1=$!
sleep 150
( fetch "$PRE10" ) &
p2=$!
wait "$p1"; r1=$?
wait "$p2"; r2=$?
echo "jars $FIX10 rc=$r1, $PRE10 rc=$r2"
for s in "$FIX10" "$PRE10"; do
  if have "$s"; then echo "$s: $(grep -m1 '^commit' "$B/jars-$s/BUILD-INFO.txt"), $(ls "$B/jars-$s/arcadedb-lib" | wc -l) jars, engine sha256 $(sha256sum "$B"/jars-$s/arcadedb-lib/arcadedb-engine-*.jar | cut -c1-64)"; else echo "$s: no library"; exit 1; fi
done

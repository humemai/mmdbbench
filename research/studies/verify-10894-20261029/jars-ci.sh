#!/usr/bin/env bash
# jars-ci.sh SHA10 FULLSHA: CI jars only (workflow build-engine-jars.yml of humemai/arcadedb-embedded-python on a GitHub runner, fetched by repros/fetch-jars.sh; up to 45 min). NO local build fallback (copied from verify-wave-20261028/jars.sh without it). Exit 0 when ~/build-scratch/jars-SHA10 holds this commit.
set -u
R=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros; B=$HOME/build-scratch; S=$1; FULL=$2; REPO=humemai/arcadedb-embedded-python
grep -q "$FULL" "$B/jars-$S/BUILD-INFO.txt" 2>/dev/null && exit 0
t=$(date -u +%FT%TZ)
gh workflow run build-engine-jars.yml -R $REPO -f repository=ArcadeData/arcadedb -f ref="$FULL" -f exclude-ha-raft-shaded=true || { echo "jars-ci.sh: workflow dispatch failed for $S" >&2; exit 1; }
run=; for _ in 1 2 3 4 5 6; do sleep 20; run=$(gh run list -R $REPO --workflow build-engine-jars.yml --limit 5 --json databaseId,createdAt --jq "[.[] | select(.createdAt >= \"$t\")] | last | .databaseId // empty"); [ -n "$run" ] && break; done
[ -n "$run" ] || { echo "jars-ci.sh: no run found for $S" >&2; exit 1; }
echo "jars-ci.sh: $S -> run $run"
timeout 2700 "$R/fetch-jars.sh" "$run"
grep -q "$FULL" "$B/jars-$S/BUILD-INFO.txt" 2>/dev/null

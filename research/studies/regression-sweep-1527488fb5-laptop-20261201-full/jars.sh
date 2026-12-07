#!/usr/bin/env bash
# REMOVE WHEN: regression-watch is retired. jars.sh SHA10 FULLSHA: make an engine library for one upstream commit available; exit 0 when ~/build-scratch/jars-SHA10 or tb-lib/SHA10 exists afterwards.
# A local build through quiet_build (build.sh, 5-10 min per commit). RW_CI=1 tries the old CI path first (workflow build-engine-jars.yml, repo archived).
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); B=$HOME/build-scratch; S=$1; FULL=$2; REPO=humemai/arcadedb-embedded-python
have() { [ -d "$B/jars-$S/arcadedb-lib" ] || [ -d "$B/tb-lib/$S/arcadedb-lib" ]; }
have && exit 0
if [ -n "${RW_CI:-}" ]; then   # off since 2026-11-29: the repo that ran the workflow is archived, so its runs stay queued for good
  t=$(date -u +%FT%TZ)
  if gh workflow run build-engine-jars.yml -R $REPO -f repository=ArcadeData/arcadedb -f ref="$FULL" -f exclude-ha-raft-shaded=true; then
    run=; for _ in 1 2 3 4 5 6; do sleep 20; run=$(gh run list -R $REPO --workflow build-engine-jars.yml --limit 5 --json databaseId,createdAt --jq "[.[] | select(.createdAt >= \"$t\")] | last | .databaseId // empty"); [ -n "$run" ] && break; done
    [ -n "$run" ] && timeout 2700 "$R/fetch-jars.sh" "$run"; grep -q "$FULL" "$B/jars-$S/BUILD-INFO.txt" 2>/dev/null && exit 0
  fi
  echo "jars.sh: CI jars for $S unavailable, building locally" >&2
fi
NEED_GB=7 JOB_MEM_GB=8 bash "$H/../../tools/quiet_build.sh" bash "$H/build.sh" "$S" && have

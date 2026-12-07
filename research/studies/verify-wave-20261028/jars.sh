#!/usr/bin/env bash
# REMOVE WHEN: regression-watch is retired. jars.sh SHA10 FULLSHA: make an engine library for one upstream commit available; exit 0 when ~/build-scratch/jars-SHA10 or tb-lib/SHA10 exists afterwards.
# 1. CI jars (workflow build-engine-jars.yml of humemai/arcadedb-embedded-python on a standard runner, fetched by repros/fetch-jars.sh; up to 45 min), 2. fallback: a local build through quiet_build (build.sh, 5-10 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); B=$HOME/build-scratch; S=$1; FULL=$2; REPO=humemai/arcadedb-embedded-python
have() { [ -d "$B/jars-$S/arcadedb-lib" ] || [ -d "$B/tb-lib/$S/arcadedb-lib" ]; }
# one fetch per commit at a time (2026-10-30: vom-10964 and vom-10975 fetched 2ccdf0c7c1 together and the second gave up mid-download): take the lock BEFORE checking, so a half-downloaded dir is never taken for a library
exec 9> "$B/.jars-$S.lock"; flock -w 5400 9 || { echo "jars.sh: lock for $S not obtained in 90 min"; exit 1; }
have && exit 0
if [ -z "${RW_NO_CI:-}" ]; then
  t=$(date -u +%FT%TZ)
  if gh workflow run build-engine-jars.yml -R $REPO -f repository=ArcadeData/arcadedb -f ref="$FULL" -f exclude-ha-raft-shaded=true; then
    run=; for _ in 1 2 3 4 5 6; do sleep 20; run=$(gh run list -R $REPO --workflow build-engine-jars.yml --limit 5 --json databaseId,createdAt --jq "[.[] | select(.createdAt >= \"$t\")] | last | .databaseId // empty"); [ -n "$run" ] && break; done
    [ -n "$run" ] && timeout 2700 "$R/fetch-jars.sh" "$run"; grep -q "$FULL" "$B/jars-$S/BUILD-INFO.txt" 2>/dev/null && exit 0
  fi
  echo "jars.sh: CI jars for $S unavailable, building locally" >&2
fi
MQ=$B/measure-queue; if [ -r "$MQ/heavy_window" ] && [ ! -e "$MQ/heavy_open" ]; then read -r _ hu _ < "$MQ/heavy_window"   # the local build is a heavy job (cap 8 GB): until the window file's date it runs only while the 03:00 heavy lane is open (CORES.md "Heavy lane")
  [[ "$(date +%F)" > "$hu" ]] || { echo "jars.sh: local build of $S is a heavy job; the heavy lane is closed (opens 03:00 KST); not building now" >&2; exit 1; }; fi
NEED_GB=7 JOB_MEM_GB=8 bash "$H/../../tools/quiet_build.sh" bash "$R/regression-sweep-888b83c926-laptop-20261027-full/build.sh" "$S" && have   # 2026-10-30: build.sh never lived in this folder; the sweep's build.sh is "the fallback of jars.sh"

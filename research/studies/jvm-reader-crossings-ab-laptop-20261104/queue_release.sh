#!/usr/bin/env bash
# queue_release.sh (2026-11-04): MEASURE-QUEUE wrapper (no '|' or '||' in a queue command): dry run, then release.sh only if it passed.
set -u
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 2
./dry.sh > dry.log 2>&1 || { echo "dry.sh failed (dry.log)"; exit 1; }
./release.sh

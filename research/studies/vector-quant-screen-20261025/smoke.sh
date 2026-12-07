#!/usr/bin/env bash
# smoke.sh: the smoke run only (10k sift128, 200 queries, every arm; the dbpedia-openai3-1536 10k slice is heavier, ~4 GB RSS: README "Run" gives its quiet_build command), pinned to cores 0-3, no quiet_build (well under 2 GB, a few minutes). Writes results to $SC/out-smoke and copies the logs' RESULT lines to smoke-results.jsonl.
set -u; H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
taskset -c 0-3 bash "$H/run_screen.sh" smoke; rc=$?
grep -h '^RESULT {' "$SC"/out-smoke/*.log 2>/dev/null | sed 's/^RESULT //' > "$H/smoke-results.jsonl"; wc -l "$H/smoke-results.jsonl"
exit $rc

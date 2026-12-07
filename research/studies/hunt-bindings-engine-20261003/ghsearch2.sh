#!/usr/bin/env bash
# ghsearch2.sh: broader single-keyword duplicate searches (issues and PRs, open and closed), up to 100 hits each; writes out/gh-search2.txt
cd "$(dirname "$0")"; rm -f out/gh-search2.txt
for p in "GraphBatch" "createVertices" "toJSON" "JSONObject" "JSONArray" "NaN" "Infinity" "timezone" "time zone" "createProperty" "schema NullPointerException" "pre-1970" "1969" "negative timestamp" "floorDiv" "toward zero" "closed database" "after close" "byte[]" "BINARY STRING" "identity hash" "toString" "rollback transaction left open" "stale cache" "LocalDate"; do
  echo "### issues: $p" >> out/gh-search2.txt
  gh search issues --repo ArcadeData/arcadedb "$p" --limit 100 --json number,title,state,updatedAt --jq '.[] | "#\(.number) \(.state) \(.updatedAt[:10]) \(.title[:150])"' >> out/gh-search2.txt 2>&1
  sleep 3
  echo "### prs: $p" >> out/gh-search2.txt
  gh search prs --repo ArcadeData/arcadedb "$p" --limit 60 --json number,title,state,updatedAt --jq '.[] | "#\(.number) \(.state) \(.updatedAt[:10]) \(.title[:150])"' >> out/gh-search2.txt 2>&1
  sleep 3
done
echo done

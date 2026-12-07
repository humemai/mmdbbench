#!/usr/bin/env bash
# dupsearch.sh "phrase" ... : search both trackers (issues and PRs) for each phrase; slow on purpose (search rate limit)
for q in "$@"; do
  echo "## $q"
  for r in ArcadeData/arcadedb ArcadeData/arcadedb-docs; do
    out=$(gh search issues --repo $r "$q" --limit 6 --json number,title,state 2>&1)
    echo "$out" | python3 -c "import json,sys
try:
  for x in json.load(sys.stdin): print('  issue $r#%s %s %s' % (x['number'],x['state'],x['title'][:90]))
except Exception as e: print('  (search error: %s)' % sys.stdin.read()[:80])" 2>/dev/null
    sleep 4
  done
  out=$(gh search prs --repo ArcadeData/arcadedb "$q" --limit 4 --json number,title,state 2>&1)
  echo "$out" | python3 -c "import json,sys
try:
  for x in json.load(sys.stdin): print('  PR #%s %s %s' % (x['number'],x['state'],x['title'][:90]))
except Exception as e: print('  (search error)')" 2>/dev/null
  sleep 4
done

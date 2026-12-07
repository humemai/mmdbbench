#!/usr/bin/env bash
# ds.sh "keywords" ... : search upstream tracker (open+closed), compact output
for k in "$@"; do echo "== $k"; gh search issues --repo ArcadeData/arcadedb "$k" --include-prs --limit 12 --json number,title,state 2>&1 | python3 -c "import json,sys
try:
  [print(i['number'],i['state'],i['title'][:110]) for i in json.load(sys.stdin)]
except Exception as e: print('ERR',e)"; done

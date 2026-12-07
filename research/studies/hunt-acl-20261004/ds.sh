#!/usr/bin/env bash
# ds.sh "kw" ... : dup search, both states
for k in "$@"; do for s in open closed; do gh search issues --repo ArcadeData/arcadedb "$k" --state $s -L 25 --json number,title | python3 -c "
import json,sys
for i in json.load(sys.stdin): print('$s'[0],i['number'],i['title'][:120])"; done; done | sort -u -k2n

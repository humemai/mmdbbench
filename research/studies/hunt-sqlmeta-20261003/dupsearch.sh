#!/usr/bin/env bash
# dupsearch.sh LABEL "phrase 1" "phrase 2" ...: gh search issues in ArcadeData/arcadedb (open and closed), 3 s apart; output out/dup-LABEL.txt
LABEL=$1; shift
OUT=out/dup-$LABEL.txt; : > $OUT
for q in "$@"; do
  echo "=== $q" >> $OUT
  for try in 1 2 3; do
    r=$(gh search issues --repo ArcadeData/arcadedb "$q" --limit 15 --json number,title,state 2>&1)
    if echo "$r" | python3 -c "import json,sys; json.load(sys.stdin)" 2>/dev/null; then
      echo "$r" | python3 -c "
import json,sys
for i in json.load(sys.stdin): print(i['number'],i['state'],i['title'][:170])" >> $OUT; break
    else sleep 8; fi
  done
  sleep 3
done

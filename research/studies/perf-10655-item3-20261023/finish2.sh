#!/usr/bin/env bash
# after the rerun of the bytes job: rebuild the PR body from the outputs and PATCH it into PR 10681. Done-line: logs/finish2.done
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-10655-item3-20261023; L=$N/logs
until [ -f $L/alloc.done ]; do sleep 30; done
[ "$(cat $L/alloc.done)" = done ] || { echo "ALLOC FAILED: $(cat $L/alloc.done)" > $L/finish2.done; exit 1; }
python3 -I $N/mkbody.py > $L/mkbody2.out 2>&1 || { echo "GATE FAILED: $(tail -n 2 $L/mkbody2.out)" > $L/finish2.done; exit 1; }
gh api -X PATCH repos/ArcadeData/arcadedb/pulls/10681 -F body=@$L/pr-body.md --jq '.html_url' > $L/finish2.done 2>&1

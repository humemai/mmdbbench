#!/usr/bin/env bash
# waits for the test and alloc jobs; if both JDKs are green, builds the PR body from their output, pushes the branch to the fork and opens the PR. Done-line: logs/finish.done
set -u
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-10655-item3-20261023; L=$N/logs; W=$BUILD_SCRATCH/wt-10655-item3
until [ -f $L/tests-jdk21.done ] && [ -f $L/tests-jdk25.done ] && [ -f $L/alloc.done ]; do sleep 30; done
python3 -I $N/mkbody.py > $L/mkbody.out 2>&1 || { echo "GATE FAILED: $(tail -n 3 $L/mkbody.out)" > $L/finish.done; exit 1; }
cd $W && git push fork perf/10655-scan-rid > $L/push.out 2>&1 || { echo "PUSH FAILED" > $L/finish.done; exit 1; }
gh pr create --repo ArcadeData/arcadedb --base main --head tae898:perf/10655-scan-rid --title "perf(#10655): a scan builds the DatabaseRID of a record once, not a RID and a copy of it" --body-file $L/pr-body.md > $L/pr-url.txt 2>&1
echo "PR: $(tail -n 1 $L/pr-url.txt)" > $L/finish.done

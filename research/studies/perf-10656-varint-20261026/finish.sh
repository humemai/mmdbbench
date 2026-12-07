#!/usr/bin/env bash
# after the test and alloc jobs: if both JDKs are green, builds the PR body from their output, pushes the branch to the fork and opens the PR. Done-line: logs/finish.done
set -u
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-10656-varint-20261026; L=$N/logs; W=$BUILD_SCRATCH/wt-10656-varint
python3 -I $N/mkbody.py > $L/mkbody.out 2>&1 || { echo "GATE FAILED: $(tail -n 3 $L/mkbody.out)" > $L/finish.done; exit 1; }
cd $W && git push fork perf/10656-varint-no-alloc > $L/push.out 2>&1 || { echo "PUSH FAILED" > $L/finish.done; exit 1; }
gh pr create --repo ArcadeData/arcadedb --base main --head tae898:perf/10656-varint-no-alloc --title "perf(#10656): reading a record header's size marker no longer allocates a long[2]" --body-file $L/pr-body.md > $L/pr-url.txt 2>&1
echo "PR: $(tail -n 1 $L/pr-url.txt)" > $L/finish.done

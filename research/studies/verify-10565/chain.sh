#!/usr/bin/env bash
# REMOVE WHEN: see run_all.sh. chain.sh BASE10 HEAD10: base probes, Neo4j, wait for the head jar build, head probes, comparisons; touches logs/ALL.done (or ALL.failed).
set -u; H=$(cd "$(dirname "$0")" && pwd); F=$H/../fresh-code-7f65a6e642-20261022; L=$H/logs; B=$1; T=$2
$H/run_all.sh $B
$H/neo.sh
until [ -f $L/build-$T.done ]; do sleep 20; done
grep -q 'engine ok' $L/build-head.out || { touch $L/ALL.failed; exit 1; }
$H/run_all.sh $T
for S in $B $T; do
  python3 $F/cy_compare.py $H/issue559.jsonl $L/neo-issue559.jsonl $L/arc-issue559-$S.jsonl > $L/cmp-issue559-$S.txt 2>&1
  python3 $F/cy_compare.py $F/min.jsonl $F/cy-out/min-neo.jsonl $L/arc-min-$S.jsonl > $L/cmp-min-$S.txt 2>&1
  python3 $F/cy_compare.py $F/min2.jsonl $F/cy-out/min2-neo.jsonl $L/arc-min2-$S.jsonl > $L/cmp-min2-$S.txt 2>&1
  python3 $F/cy_compare.py $F/cy.jsonl $F/cy-out/neo.jsonl $L/arc-cy-$S.jsonl > $L/cmp-cy-$S.txt 2>&1
done
touch $L/ALL.done

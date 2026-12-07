#!/usr/bin/env bash
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
# shrink.sh REPS_JSONL NAME ROUNDS : fresh-database row shrinking. Each round: every one-row-removed variant of each rep -> run_all (FRESH=1) -> keep the smallest variant that stays in the same class.
set -u
F=$(cd "$(dirname "$0")" && pwd); cd "$F"; R=$1; N=$2; K=${3:-4}
cp "$R" out/$N.r0.jsonl
for r in $(seq 1 $K); do
  p=$((r-1))
  python3 -I shrink_w.py variants out/$N.r$p.jsonl out/$N.v$r.jsonl
  FRESH=1 QTMO=${QTMO:-5} ./run_all.sh out/$N.v$r.jsonl out/$N.v$r > /dev/null 2>&1
  python3 -I shrink_w.py select out/$N.r$p.jsonl out/$N.v$r.jsonl out/$N.v$r out/$N.r$r.jsonl
  python3 -I -c "
import json
for l in open('out/$N.r$r.jsonl'):
    c=json.loads(l); print('round $r', c['id'], sum(len(v) for v in c['rows'].values()), 'rows')"
  cmp -s out/$N.r$r.jsonl out/$N.r$p.jsonl && break
done
cp out/$N.r$r.jsonl out/$N.final.jsonl

#!/usr/bin/env bash
# queue4.sh: Neo4j yardstick (lane text vs LSQB's text) after queue3, one cell at a time on cores 6-7.
cd "$(dirname "$0")"
end=$(( $(date +%s) + 6*3600 ))
until grep -q "QUEUE3 DONE" ~/hunt-work/lsqb-20261004/queue3.log 2>/dev/null || [ "$(date +%s)" -ge $end ]; do sleep 20; done
grep -q "QUEUE3 DONE" ~/hunt-work/lsqb-20261004/queue3.log || { echo "queue3 not done by deadline"; exit 1; }
echo "== yardA-neo4j $(date -u +%T)"; ./run_neo4j.sh 1000 20000 5 yardA-neo4j
echo "== yardS-neo4j $(date -u +%T)"; ./run_neo4j.sh 2000 30000 3 yardS-neo4j
echo "QUEUE4 DONE $(date -u +%T)"

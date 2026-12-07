#!/usr/bin/env bash
# queue3.sh: the upstream minimal repro (AntiJoinRepro) after queue2, one container at a time on cores 6-7.
cd "$(dirname "$0")"
end=$(( $(date +%s) + 5*3600 ))
until grep -q "QUEUE2 DONE" ~/hunt-work/lsqb-20261004/queue2.log 2>/dev/null || [ "$(date +%s)" -ge $end ]; do sleep 20; done
grep -q "QUEUE2 DONE" ~/hunt-work/lsqb-20261004/queue2.log || { echo "queue2 not done by deadline"; exit 1; }
for a in "98a1 25" "98a1 21" "oct 25"; do set -- $a
  echo "== antijoin-$1-j$2 $(date -u +%T)"; ./runsmall.sh ../AntiJoinRepro.java $1 $2 ../out/antijoin-$1-j$2.txt
done
echo "QUEUE3 DONE $(date -u +%T)"

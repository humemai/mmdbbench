#!/usr/bin/env bash
# queue2.sh: small correctness programs after queue1 (one container at a time on cores 6-7).
cd "$(dirname "$0")"
end=$(( $(date +%s) + 4*3600 ))
until grep -q "QUEUE1 DONE" ~/hunt-work/lsqb-20261004/queue1.log 2>/dev/null || [ "$(date +%s)" -ge $end ]; do sleep 20; done
grep -q "QUEUE1 DONE" ~/hunt-work/lsqb-20261004/queue1.log || { echo "queue1 not done by deadline"; exit 1; }
for J in 25 21; do for L in 98a1 oct; do
  echo "== matchnot-$L-j$J $(date -u +%T)"; ./runsmall.sh ../MatchNotRepro.java $L $J ../out/matchnot-$L-j$J.txt
  echo "== wheretwice-$L-j$J $(date -u +%T)"; ./runsmall.sh ../WhereTwice.java $L $J ../out/wheretwice-$L-j$J.txt
done; done
echo "== matchnot-2691-j25 $(date -u +%T)"; ./runsmall.sh ../MatchNotRepro.java 2691 25 ../out/matchnot-2691-j25.txt
echo "QUEUE2 DONE $(date -u +%T)"

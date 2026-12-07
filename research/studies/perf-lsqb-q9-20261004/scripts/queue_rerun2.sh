#!/usr/bin/env bash
# queue_rerun2.sh: after queue_rerun.sh, a second anti-join pair in the reverse order (snapshot, then main), so the
# pin-vs-main comparison is ABBA (the first pair ran main at 2.8 GHz and the snapshot at 3.2 GHz).
cd "$(dirname "$0")"
O=../out/rerun-0bb737d458
end=$(( $(date +%s) + 3600 ))
until grep -q "QUEUE-RERUN DONE" ~/hunt-work/lsqb-20261004/queue-rerun.log 2>/dev/null || [ "$(date +%s)" -ge $end ]; do sleep 20; done
grep -q "QUEUE-RERUN DONE" ~/hunt-work/lsqb-20261004/queue-rerun.log || { echo "queue_rerun not done by deadline"; exit 1; }
for a in "oct 25" "0bb7 25"; do set -- $a
  [ -f "$O/antijoin-$1-j$2-b.txt" ] && grep -q "^rc=0" "$O/antijoin-$1-j$2-b.txt" && continue
  echo "== antijoin-$1-j$2-b $(date -u +%T)"; ./rerun.sh AntiJoinRepro $1 $2 antijoin-$1-j$2-b
done
echo "QUEUE-RERUN2 DONE $(date -u +%T)"

#!/usr/bin/env bash
# Stop the first queue right after ts_native_ts100 new r1 (so rep 1 stays a
# pin/new pair), then relaunch with documents analytics first (coordinator,
# 2026-10-04). Deadline: give up after 20 min of waiting.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004
PG=$(awk '{print $2}' $N/driver.pgid)
deadline=$(( $(date +%s) + 1200 ))
until grep -q 'END   ts_native_ts100 new r1' $N/driver.log; do
  [ $(date +%s) -gt $deadline ] && { echo "requeue: deadline passed" >> $N/driver.log; exit 1; }
  sleep 2
done
kill -- -"$PG" 2>/dev/null
sleep 1
docker ps -q --filter label=refresh-ab=1 | xargs -r docker rm -f -v
echo "[$(date -Iseconds)] requeue: stopped pgid $PG after ts_native new r1; relaunching" >> $N/driver.log
cd $N && setsid nohup python3 -u refresh_ab.py --resume --reps 3 --cells docs_olap_tpch1,ts_native_ts100,dense_fp32_tiny,dense_int8_tiny,sparse_int8_tiny,sparse_fp32_tiny,e2_hybrid_50k,graph_olap_sf1_gav,graph_olap_sf1_nogav >> $N/driver.log 2>&1 &
echo "pgid $!" > $N/driver.pgid

#!/usr/bin/env bash
# Restart the driver at the docs_olap_tpch1 rep-2 pair boundary so every later
# row records env_start/env_end (load, cpu0-3 clock, containers, power profile).
# Deadline 40 min.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004
PG=1623783
deadline=$(( $(date +%s) + 2400 ))
until grep -q 'END   docs_olap_tpch1 new r2' $N/driver.log; do
  [ $(date +%s) -gt $deadline ] && { echo "requeue2: deadline passed" >> $N/driver.log; exit 1; }
  sleep 2
done
kill -- -"$PG" 2>/dev/null
sleep 1
docker ps -q --filter label=refresh-ab=1 | xargs -r docker rm -f -v
echo "[$(date -Iseconds)] requeue2: stopped pgid $PG after docs_olap_tpch1 new r2; relaunching with env snapshots" >> $N/driver.log
cd $N && setsid nohup python3 -u refresh_ab.py --resume --reps 3 --cells docs_olap_tpch1,ts_native_ts100,dense_fp32_tiny,dense_int8_tiny,sparse_int8_tiny,sparse_fp32_tiny,e2_hybrid_50k,graph_olap_sf1_gav,graph_olap_sf1_nogav >> $N/driver.log 2>&1 &
echo "pid $!" > $N/driver.pgid

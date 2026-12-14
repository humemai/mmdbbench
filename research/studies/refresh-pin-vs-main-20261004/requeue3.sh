#!/usr/bin/env bash
# After the docs_olap_tpch1 rep-3 pair (balanced), restart the driver with the
# profile-aware resume (coordinator 2026-10-04: power-saver -> balanced at
# ~06:19Z; measure every cell under balanced). Deadline 40 min.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004
PG=1768780
deadline=$(( $(date +%s) + 2400 ))
until grep -q 'END   docs_olap_tpch1 new r3' $N/driver.log; do
  [ $(date +%s) -gt $deadline ] && { echo "requeue3: deadline passed" >> $N/driver.log; exit 1; }
  sleep 2
done
kill -- -"$PG" 2>/dev/null
sleep 1
docker ps -q --filter label=refresh-ab=1 | xargs -r docker rm -f -v
echo "[$(date -Iseconds)] requeue3: stopped pgid $PG after docs_olap_tpch1 new r3; relaunching profile-aware (balanced)" >> $N/driver.log
cd $N && setsid nohup python3 -u refresh_ab.py --resume --reps 3 --cells docs_olap_tpch1,docs_oltp_sf0.1,graph_oltp_sf1,sparse_int8_tiny,sparse_fp32_tiny,ts_native_ts100,dense_fp32_tiny,dense_int8_tiny,e2_hybrid_50k,graph_olap_sf1_gav,graph_olap_sf1_nogav,docs_oltp_sf0.01,graph_oltp_micro >> $N/driver.log 2>&1 &
echo "pid $!" > $N/driver.pgid

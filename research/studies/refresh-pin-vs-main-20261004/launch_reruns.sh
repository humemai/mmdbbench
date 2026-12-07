#!/usr/bin/env bash
# Coordinator rule: re-run every flagged balanced pin/new pair once (load>6,
# clock diff>10%, memory stall, swap-in). Waits for the main pass's ALL-DONE
# (deadline 40 min), then runs the flagged pairs in cell-priority order, the
# driver itself pinned to cores 12-15.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004
deadline=$(( $(date +%s) + 2400 ))
until grep -q -E 'ALL-DONE|ABORT' $N/driver.log; do
  [ $(date +%s) -gt $deadline ] && { echo "launch_reruns: deadline passed" >> $N/driver.log; exit 1; }
  sleep 5
done
grep -q ABORT $N/driver.log && { echo "launch_reruns: main pass aborted; not launching" >> $N/driver.log; exit 1; }
cd $N && python3 analyze.py > tables.md 2>&1
PAIRS=$(python3 - <<'PY'
import json
order = ["docs_olap_tpch1", "docs_oltp_sf0.1", "graph_oltp_sf1", "sparse_int8_tiny", "sparse_fp32_tiny",
         "ts_native_ts100", "dense_fp32_tiny", "dense_int8_tiny", "e2_hybrid_50k", "graph_olap_sf1_gav",
         "graph_olap_sf1_nogav", "docs_oltp_sf0.01", "graph_oltp_micro"]
fl = json.load(open("flagged_pairs_balanced.json"))
specific = lambda why: any(w != "load>6" for w in why)
fl.sort(key=lambda x: (order.index(x[0]) if x[0] in order else 99, not specific(x[2]), x[1]))
print(",".join(f"{c}:{r}" for c, r, _ in fl))
PY
)
echo "[$(date -Iseconds)] launch_reruns: flagged balanced pairs -> $PAIRS" >> $N/driver.log
setsid nohup taskset -c 12-15 python3 -u refresh_ab.py --resume --tag rerun --pairs "$PAIRS" >> $N/driver.log 2>&1 &
echo "pid $!" > $N/driver.pgid

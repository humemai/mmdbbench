#!/usr/bin/env bash
# Start the re-run pass now: every flagged balanced pair once, in cell-priority
# order, driver pinned to cores 12-15, timed containers on 0-3 as always.
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/refresh-pin-vs-main-20261004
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
echo "[$(date -Iseconds)] start_reruns: flagged balanced pairs -> $PAIRS" >> $N/driver.log
setsid nohup taskset -c 12-15 python3 -u refresh_ab.py --resume --tag rerun --pairs "$PAIRS" >> $N/driver.log 2>&1 &
echo "pid $!" > $N/driver.pgid

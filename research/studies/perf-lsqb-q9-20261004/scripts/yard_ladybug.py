#!/usr/bin/env python3
"""Yardstick: LadybugDB through the lane's own adapter (l2_graph.LadybugGraph) on the same capped slice.

Runs inside dbbench:client with the harness mounted read-only at /work and the corpus at /data/ldbc, under
BENCH_GRAPH_PERSON_LIMIT / BENCH_GRAPH_MSG_LIMIT. Loads persons + KNOWS + the message half exactly as the lane does,
CHECKPOINTs (post_build), then times LSQB q6 and q9 with the adapter's own texts (run_olap): one cold pass and
ROUNDS timed passes each, interleaved.

    python /scripts/yard_ladybug.py ROUNDS
"""
import os
import sys
import time

sys.path.insert(0, "/work")
os.environ.setdefault("BENCH_GRAPH_SOURCE", "ldbc")
os.environ.setdefault("BENCH_GRAPH_DATA", "/data/ldbc")
import l2_graph  # noqa: E402
import ldbc_snb  # noqa: E402

ROUNDS = int(sys.argv[1])
SCALE = "sf1full"
l2_graph.gen_persons = lambda _n: ldbc_snb.gen_persons(SCALE)
l2_graph.gen_edges = lambda _n: ldbc_snb.gen_edges(SCALE)
ad = l2_graph.ADAPTERS["ladybug_graph"]()
ad._scale = SCALE
ad._load_messages = True
ad.connect()
t = time.time()
ad.build(ldbc_snb.SCALE_PERSONS[SCALE])
ad.build_messages()
ad.post_build("olap")
print(f"RESULT ladybug {ad.version} {ad.row_extra} caps persons={ldbc_snb.PERSON_LIMIT} msgs={ldbc_snb.MSG_LIMIT} "
      f"built in {time.time() - t:.1f} s {ad.msg_counts}", flush=True)
print("TEXT lsqb_q9", ad.LSQB["lsqb_q9"], flush=True)
qs = ("lsqb_q6", "lsqb_q9")
times = {q: [] for q in qs}
for q in qs:
    t = time.perf_counter()
    rows = ad.run_olap(q)
    print(f"RESULT {q} cold {time.perf_counter() - t:.4f} s answer {rows}", flush=True)
for r in range(ROUNDS):
    for q in qs:
        t = time.perf_counter()
        rows = ad.run_olap(q)
        dt = time.perf_counter() - t
        times[q].append(dt)
        print(f"RESULT {q} run{r} {dt:.4f} s answer {rows}", flush=True)
for q in qs:
    s = sorted(times[q])
    print(f"SUMMARY ladybug {q} n={len(s)} median {s[len(s) // 2]:.4f} min {s[0]:.4f}", flush=True)
ad.close()

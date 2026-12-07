#!/usr/bin/env python3
"""Yardstick: Neo4j through the lane's own adapter (l2_graph.Neo4jGraph, Bolt) on the same capped slice, asked LSQB
q6 and q9 in the lane's text (graph_common.LSQB_QUERIES, property inequality) and in LSQB's own text (node inequality).
Does the text change Neo4j's time? One cold pass and ROUNDS timed passes per text, interleaved.

    BENCH_SERVER_HOST=lsqbneo python /scripts/yard_neo4j.py ROUNDS
"""
import os
import sys
import time

sys.path.insert(0, "/work")
os.environ.setdefault("BENCH_GRAPH_SOURCE", "ldbc")
os.environ.setdefault("BENCH_GRAPH_DATA", "/data/ldbc")
import graph_common  # noqa: E402
import l2_graph  # noqa: E402
import ldbc_snb  # noqa: E402

ROUNDS = int(sys.argv[1])
SCALE = "sf1full"
l2_graph.gen_persons = lambda _n: ldbc_snb.gen_persons(SCALE)
l2_graph.gen_edges = lambda _n: ldbc_snb.gen_edges(SCALE)
ad = l2_graph.ADAPTERS["neo4j_graph"]()
ad._scale = SCALE
ad._load_messages = True
ad.connect()
t = time.time()
ad.build(ldbc_snb.SCALE_PERSONS[SCALE])
ad.build_messages()
ad.post_build("olap")
print(f"RESULT neo4j {ad.version} caps persons={ldbc_snb.PERSON_LIMIT} msgs={ldbc_snb.MSG_LIMIT} built in "
      f"{time.time() - t:.1f} s {ad.msg_counts}", flush=True)
CHAIN = ("MATCH (person1:Person)-[:KNOWS]-(person2:Person)-[:KNOWS]-(person3:Person)"
         "-[:HAS_INTEREST]->(tag:Tag) ")
Q = {"q9_lane": graph_common.LSQB_QUERIES["lsqb_q9"],
     "q9_node": CHAIN + "WHERE NOT (person1)-[:KNOWS]-(person3) AND person1 <> person3 RETURN count(*) AS n",
     "q6_lane": graph_common.LSQB_QUERIES["lsqb_q6"],
     "q6_node": CHAIN + "WHERE person1 <> person3 RETURN count(*) AS n"}
times = {q: [] for q in Q}
for q, text in Q.items():
    t = time.perf_counter()
    rows = ad.run_cypher(text)
    print(f"RESULT {q} cold {time.perf_counter() - t:.4f} s answer {rows}", flush=True)
for r in range(ROUNDS):
    for q, text in Q.items():
        t = time.perf_counter()
        rows = ad.run_cypher(text)
        dt = time.perf_counter() - t
        times[q].append(dt)
        print(f"RESULT {q} run{r} {dt:.4f} s answer {rows}", flush=True)
for q in Q:
    s = sorted(times[q])
    print(f"SUMMARY neo4j {q} n={len(s)} median {s[len(s) // 2]:.4f} min {s[0]:.4f}", flush=True)
ad.close()

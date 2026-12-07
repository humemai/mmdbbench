#!/usr/bin/env python3
"""Write the l2 analytics lane's capped LSQB slice to TSV files a Java repro can load.

The streams are the lane's own (benchmarks/experiments/ldbc_snb.py, read-only):
gen_persons / gen_edges for Person and KNOWS, MessageCorpus.vertex_spec /
edge_spec for the message half, under BENCH_GRAPH_PERSON_LIMIT and
BENCH_GRAPH_MSG_LIMIT, which must be set before the import (ldbc_snb reads them
at import time). Order and content are what ArcadeGraphEmbedded.build and
build_messages consume.

    BENCH_GRAPH_PERSON_LIMIT=1000 BENCH_GRAPH_MSG_LIMIT=20000 \
      taskset -c 6-7 python3 export_lsqb.py ~/hunt-work/lsqb-20261004/data/p1000_m20000
"""
import os
import sys

REPO = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")
sys.path.insert(0, os.path.join(REPO, "benchmarks/experiments"))
os.environ.setdefault("BENCH_GRAPH_SOURCE", "ldbc")
os.environ.setdefault("BENCH_GRAPH_DATA", os.path.expanduser("~/bench-data/ldbc"))
import ldbc_snb  # noqa: E402

OUT = sys.argv[1]
SCALE = "sf1full"   # the lane's analytics tier; capped by the two env vars above
os.makedirs(OUT, exist_ok=True)
n_p = n_k = 0
with open(f"{OUT}/persons.tsv", "w") as f:
    for i, name, age, city in ldbc_snb.gen_persons(SCALE):
        f.write(f"{i}\t{name}\t{age}\t{city}\n")
        n_p += 1
with open(f"{OUT}/knows.tsv", "w") as f:
    for s, d, since in ldbc_snb.gen_edges(SCALE):
        f.write(f"{s}\t{d}\t{since}\n")
        n_k += 1
mc = ldbc_snb.MessageCorpus(SCALE)
nv = {}
with open(f"{OUT}/msg_vertices.tsv", "w") as f:
    for label, ids in mc.vertex_spec():
        for vid in ids:
            f.write(f"{label}\t{vid}\n")
            nv[label] = nv.get(label, 0) + 1
ne = {}
with open(f"{OUT}/msg_edges.tsv", "w") as f:
    for rel, sl, dl, gen in mc.edge_spec():
        for s, d in gen():
            f.write(f"{rel}\t{sl}\t{dl}\t{s}\t{d}\n")
            ne[rel] = ne.get(rel, 0) + 1
with open(f"{OUT}/manifest.txt", "w") as f:
    f.write(f"person_limit={ldbc_snb.PERSON_LIMIT} msg_limit={ldbc_snb.MSG_LIMIT} scale={SCALE}\n")
    f.write(f"persons={n_p} knows={n_k}\nvertices={nv}\nedges_streamed={ne}\n")
print(open(f"{OUT}/manifest.txt").read())

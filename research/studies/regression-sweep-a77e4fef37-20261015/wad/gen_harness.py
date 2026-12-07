"""gen_harness.py N OUTDIR: write the lane's own synthetic graph (graph_common.gen_persons / gen_edges) as persons.tsv, edges.tsv.
REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed."""
import os, sys
sys.path.insert(0, "$REPOS/humemai/arcadedb-embedded-python/benchmarks/experiments")
import graph_common as G
n, out = int(sys.argv[1]), sys.argv[2]
os.makedirs(out, exist_ok=True)
with open(f"{out}/persons.tsv", "w") as f:
    for i, name, age, city in G.gen_persons(n):
        f.write(f"{i}\t{name}\t{age}\t{city}\n")
ne = 0
with open(f"{out}/edges.tsv", "w") as f:
    for s, d, y in G.gen_edges(n):
        f.write(f"{s}\t{d}\t{y}\n"); ne += 1
print("persons", n, "edges", ne, "DEGREE_CAP", G.DEGREE_CAP, "AVG", G.AVG_OUT_DEGREE, "N_CITIES", G.N_CITIES)

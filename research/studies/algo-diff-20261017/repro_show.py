# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
# repro_show.py OUTDIR : print ArcadeDB vs NetworkX for the minimal repros
import sys, json, networkx as nx
d = sys.argv[1]
for g in ["r1", "r2", "r3", "r4"]:
    V = [l for l in open(f"repro/{g}.tsv") if l.startswith("V")]; n = len(V)
    E = [tuple(map(int, l.split("\t")[2:4])) for l in open(f"repro/{g}.tsv") if l.startswith("E")]
    rows = {json.loads(l)["id"]: json.loads(l) for l in open(f"{d}/{g}.jsonl")}
    ug = nx.Graph(); ug.add_nodes_from(range(n)); ug.add_edges_from((a, b) for a, b in E if a != b)
    print(g, "vertices", n, "edges (src,dst)", E)
    r = rows[1]
    print("  triangleCount arcade", {x["u"]: x["triangles"] for x in r["rows"]} if r["rows"] else r, "| networkx", nx.triangles(ug))
    if g == "r4":
        got = [round(x["score"], 5) for x in rows[2]["rows"]]
        for nm, ed in (("loop once", E), ("loop twice", E + [(1, 1)])):
            dg = nx.DiGraph(); dg.add_nodes_from(range(n))
            for a, b in ed:
                for x, y in ([(a, b)] + ([(b, a)] if a != b else [])):
                    if dg.has_edge(x, y): dg[x][y]["m"] += 1
                    else: dg.add_edge(x, y, m=1)
            if nm == "loop twice":
                dg[1][1]["m"] = 2
            pr = nx.pagerank(dg, alpha=0.85, tol=1e-14, max_iter=1000, weight="m")
            print("  pagerank BOTH arcade", got, "| networkx", nm, [round(pr[i], 5) for i in range(n)])

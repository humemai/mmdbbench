# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
import sys, json, networkx as nx
sub = sys.argv[1]
for g in ["t1","t2","t3","t4","t5","t6"]:
    E = [tuple(map(int, l.split("\t")[2:4])) for l in open(f"micro/{g}.tsv") if l.startswith("E")]
    rows = {json.loads(l)["id"]: json.loads(l) for l in open(f"out/micro-{sub}/{g}.jsonl")}
    ug = nx.Graph(); ug.add_nodes_from(range(5)); ug.add_edges_from((a, b) for a, b in E if a != b)
    tri = nx.triangles(ug)
    print(g, "edges", E)
    r = rows[1]; print("  tri arcade", {x["u"]: x["triangles"] for x in r["rows"]} if r["rows"] else r, "nx", tri)
    for qid, d in ((2, "OUT"), (3, "BOTH"), (4, "IN")):
        dg = nx.DiGraph(); dg.add_nodes_from(range(5))
        for a, b in E:
            a, b = (b, a) if d == "IN" else (a, b)
            for x, y in ([(a, b)] + ([(b, a)] if d == "BOTH" and a != b else [])):
                if dg.has_edge(x, y): dg[x][y]["m"] += 1
                else: dg.add_edge(x, y, m=1)
        pr = nx.pagerank(dg, alpha=0.85, tol=1e-14, max_iter=1000, weight="m")
        got = {x["u"]: x["score"] for x in rows[qid]["rows"]}
        print("  pr", d, "arcade", [round(got.get(i, -1), 5) for i in range(5)], "nx", [round(pr[i], 5) for i in range(5)])

print("--- betweenness (normalized:false), directed")
for g in ["t1","t2","t3","t4","t5","t6"]:
    E = [tuple(map(int, l.split("\t")[2:4])) for l in open(f"micro/{g}.tsv") if l.startswith("E")]
    rows = {json.loads(l)["id"]: json.loads(l) for l in open(f"out/micro-{sub}/{g}.jsonl")}
    got = [x["score"] for x in rows[5]["rows"]]
    m = nx.MultiDiGraph(); m.add_nodes_from(range(5)); m.add_edges_from((a, b) for a, b in E if a != b)
    sd = nx.DiGraph(); sd.add_nodes_from(range(5)); sd.add_edges_from((a, b) for a, b in E if a != b)
    print(g, E, "arcade", got, "dirMulti", [round(v, 3) for v in nx.betweenness_centrality(m, normalized=False).values()], "dirSimple", [round(v, 3) for v in nx.betweenness_centrality(sd, normalized=False).values()])

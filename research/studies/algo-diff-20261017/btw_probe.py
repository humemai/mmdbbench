# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
import json, sys, networkx as nx
d = sys.argv[1]; G = json.load(open(f"{d}/graph.json")); n = G["n"]
meta = json.load(open(f"{d}/meta.json")); bid = [int(k) for k, v in meta.items() if v["kind"] == "btw"]
if not bid: sys.exit()
rows = [json.loads(l) for l in open(f"{d}/out.jsonl") if json.loads(l)["id"] == bid[0]][0]["rows"]
got = {x["u"]: x["score"] for x in rows}
for name, mk in (("dirMulti", nx.MultiDiGraph), ("dirSimple", nx.DiGraph)):
    g = mk(); g.add_nodes_from(range(n)); g.add_edges_from((a, b) for a, b, t, w in G["E"] if a != b)
    b = nx.betweenness_centrality(g, normalized=False)
    md = max(abs(b[u] - got[u]) for u in range(n)); print(d, G["mode"], n, name, "maxdiff", round(md, 6))
# any self-loops / dup in graph?
print(" loops", sum(1 for a, b, t, w in G["E"] if a == b), "dups", len(G["E"]) - len({(a, b) for a, b, t, w in G["E"]}))
# Brandes counting parallel edges as separate paths, self-loops ignored
import collections
adj = collections.defaultdict(list)
for a, b, t, w in G["E"]:
    if a != b: adj[a].append(b)
bc = {v: 0.0 for v in range(n)}
for s in range(n):
    S = []; P = {v: [] for v in range(n)}; sig = dict.fromkeys(range(n), 0.0); sig[s] = 1.0; D = {s: 0}; Q = collections.deque([s])
    while Q:
        v = Q.popleft(); S.append(v)
        for w in adj[v]:
            if w not in D: D[w] = D[v] + 1; Q.append(w)
            if D[w] == D[v] + 1: sig[w] += sig[v]; P[w].append(v)
    de = dict.fromkeys(range(n), 0.0)
    while S:
        w = S.pop()
        for v in P[w]: de[v] += sig[v] / sig[w] * (1 + de[w])
        if w != s: bc[w] += de[w]
print(" multiplicity-Brandes maxdiff", round(max(abs(bc[u] - got[u]) for u in range(n)), 6))

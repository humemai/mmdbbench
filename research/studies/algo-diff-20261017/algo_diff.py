# REMOVE WHEN: the algo-diff hunt is folded into issues-trail.md and its folder archived.
# algo_diff.py gen DIR SEED N DEG MODE   |  algo_diff.py check DIR     (MODE: int float geo neg)
import sys, json, random, math, collections, itertools
import networkx as nx
TYPES = [None, ('E1',), ('E2',), ('E1', 'E2')]
DIRS = ['OUT', 'IN', 'BOTH']
def tj(t): return "[" + ", ".join(f"'{x}'" for x in t) + "]"

def gen(d, seed, n, deg, mode):
    R = random.Random(seed)
    xs = [(R.randint(0, 100), R.randint(0, 100)) for _ in range(n)]
    blocks = max(1, n // R.choice([5, 20, 400]))   # disconnected parts
    blk = [R.randrange(blocks) for _ in range(n)]
    byb = collections.defaultdict(list)
    for i, b in enumerate(blk): byb[b].append(i)
    pot = [R.randint(0, 6) for _ in range(n)]
    E = []
    m = int(n * deg)
    while len(E) < m:
        a = R.randrange(n)
        c = R.random()
        if c < 0.03: b = a
        elif c < 0.20 and E:           # multi-edge: repeat an endpoint pair
            a, b = E[R.randrange(len(E))][:2]
        else: b = R.choice(byb[blk[a]]) if R.random() < 0.97 else R.randrange(n)
        t = 'E1' if R.random() < 0.6 else 'E2'
        if mode == 'int': w = R.choice([0, 0, 1, 1, 2, 3, 4])
        elif mode == 'float': w = R.randint(1, 40) / 4
        elif mode == 'geo': w = math.dist(xs[a], xs[b]) * (1 + R.randint(0, 3) / 4)
        else: w = R.randint(0, 5) + pot[a] - pot[b]    # negative edges, no negative cycle in OUT/IN
        E.append((a, b, t, w))
    with open(f"{d}/g.tsv", "w") as f:
        for i, (x, y) in enumerate(xs): f.write(f"V\t{i}\t{x}\t{y}\n")
        for a, b, t, w in E: f.write(f"E\t{t}\t{a}\t{b}\t{w!r}\n")
    json.dump({"n": n, "mode": mode, "E": E, "xs": xs, "seed": seed}, open(f"{d}/graph.json", "w"))
    Q = []; M = {}
    def add(kind, lang, q, **meta):
        i = len(Q) + 1; Q.append({"id": i, "lang": lang, "q": q}); M[i] = dict(kind=kind, **meta)
    pairs = [(R.randrange(n), R.randrange(n)) for _ in range(28)] + [(s, s) for s in R.sample(range(n), 3)]
    arrow = {'OUT': ('-', '->'), 'IN': ('<-', '-'), 'BOTH': ('-', '-')}
    for s, t in pairs:
        for _ in range(2):
            dr = R.choice(DIRS); ty = R.choice(TYPES)
            if mode == 'neg' and dr == 'BOTH': dr = 'OUT'
            tq = f", '{ty[0]}'" if ty and len(ty) == 1 else ""
            if ty is None or len(ty) == 1:
                if mode != 'neg': add('sql_sp', 'sql', f"SELECT shortestPath(@{s}@, @{t}@, '{dr}'{tq}) AS p", s=s, t=t, dir=dr, ty=ty)
            opt = "{'direction':'%s'%s}" % (dr, f",'edgeTypeNames':{tj(ty)}" if ty else "")
            if mode != 'neg':
                add('sql_dij', 'sql', f"SELECT dijkstra(@{s}@, @{t}@, 'w', {opt}) AS p", s=s, t=t, dir=dr, ty=ty)
                add('sql_astar0', 'sql', f"SELECT astar(@{s}@, @{t}@, 'w', {opt}) AS p", s=s, t=t, dir=dr, ty=ty)
            if mode == 'geo':
                opt2 = opt[:-1] + ",'vertexAxisNames':['x','y'],'heuristicFormula':'EUCLIDEAN'}"
                add('sql_astar', 'sql', f"SELECT astar(@{s}@, @{t}@, 'w', {opt2}) AS p", s=s, t=t, dir=dr, ty=ty)
            if dr != 'BOTH':
                add('sql_bf', 'sql', f"SELECT bellmanFord(@{s}@, @{t}@, 'w', '{dr}') AS p", s=s, t=t, dir=dr, ty=None)
            if s != t:
                hop = R.choice(['*', '*..3', '*..6'])
                lo, a2 = arrow[dr]; rel = f"[:{'|'.join(ty)}{hop}]" if ty else f"[{hop}]"
                pat = f"(a){lo}{rel}{a2}(b)"
                add('cy_sp', 'opencypher', f"MATCH (a:N {{uid:{s}}}),(b:N {{uid:{t}}}) MATCH p=shortestPath({pat}) RETURN length(p) AS l, [x IN nodes(p)|x.uid] AS u", s=s, t=t, dir=dr, ty=ty, hop=hop)
                if n <= 200:
                    pat2 = f"(a){lo}{rel}{a2}(b)"
                    add('cy_allsp', 'opencypher', f"MATCH (a:N {{uid:{s}}}),(b:N {{uid:{t}}}) MATCH p=allShortestPaths({pat2}) RETURN length(p) AS l, [x IN nodes(p)|x.uid] AS u", s=s, t=t, dir=dr, ty=ty, hop=hop)
            rt = R.choice(['E1', 'E2'])
            if mode != 'neg':
                add('algo_dij', 'opencypher', f"MATCH (a:N {{uid:{s}}}),(b:N {{uid:{t}}}) CALL algo.dijkstra(a,b,'{rt}','w','{dr}') YIELD path, weight RETURN path, weight", s=s, t=t, dir=dr, ty=(rt,))
                add('algo_astar0', 'opencypher', f"MATCH (a:N {{uid:{s}}}),(b:N {{uid:{t}}}) CALL algo.astar(a,b,'{rt}','w') YIELD path, weight RETURN path, weight", s=s, t=t, dir='BOTH', ty=(rt,))
            if mode == 'geo':
                add('algo_astar', 'opencypher', f"MATCH (a:N {{uid:{s}}}),(b:N {{uid:{t}}}) CALL algo.astar(a,b,'{rt}','w','x','y') YIELD path, weight RETURN path, weight", s=s, t=t, dir='BOTH', ty=(rt,))
            add('algo_bf', 'opencypher', f"MATCH (a:N {{uid:{s}}}),(b:N {{uid:{t}}}) CALL algo.bellmanford(a,b,'{rt}','w') YIELD path, weight, negativeCycle RETURN path, weight, negativeCycle", s=s, t=t, dir='OUT', ty=(rt,))
        s = pairs[0][0]
    for s in R.sample(range(n), min(n, 12)):
        dr = R.choice(DIRS); rt = R.choice(['E1', 'E2']); md = R.choice([1, 2, 3, 50])
        add('algo_bfs', 'opencypher', f"MATCH (a:N {{uid:{s}}}) CALL algo.bfs(a,'{rt}','{dr}',{md}) YIELD node, depth RETURN node.uid AS u, depth", s=s, dir=dr, ty=(rt,), md=md)
        if n <= 800:
            for _ in range(2):
                dr = R.choice(DIRS); ty = R.choice(TYPES); lo, hi = R.choice([(1, 1), (1, 2), (2, 3), (0, 2), (1, 3), (3, 3)])
                lo_, a2 = arrow[dr]; rel = f"[:{'|'.join(ty)}*{lo}..{hi}]" if ty else f"[*{lo}..{hi}]"
                add('cy_varlen', 'opencypher', f"MATCH (a:N {{uid:{s}}}){lo_}{rel}{a2}(b) RETURN b.uid AS u, count(*) AS c", s=s, dir=dr, ty=ty, lo=lo, hi=hi)
    for ty in TYPES:
        arg = "" if ty is None else (f"'{ty[0]}'" if len(ty) == 1 else tj(ty))
        add('wcc', 'opencypher', f"CALL algo.wcc({arg}) YIELD node, componentId RETURN node.uid AS u, componentId", ty=ty)
        add('scc', 'opencypher', f"CALL algo.scc({arg}) YIELD node, componentId RETURN node.uid AS u, componentId", ty=ty)
        add('tri', 'opencypher', f"CALL algo.triangleCount({arg}) YIELD node, triangles RETURN node.uid AS u, triangles", ty=ty)
    for dr in DIRS:
        add('pagerank', 'opencypher', "CALL algo.pagerank({dampingFactor:0.85, maxIterations:300, tolerance:1e-13, direction:'%s'}) YIELD node, score RETURN node.uid AS u, score" % dr, dir=dr)
    for ty in TYPES:
        arg = "null" if ty is None else (f"'{ty[0]}'" if len(ty) == 1 else tj(ty))
        for dr in DIRS:
            for fn, nm in (('degreeCentrality', 'deg'), ('closeness', 'clo'), ('harmonicCentrality', 'har'), ('eccentricity', 'ecc')):
                if n > 800 and ty is not None and len(ty) > 1: continue
                pn = {'deg': 'algo.degree', 'clo': 'algo.closeness', 'har': 'algo.harmonic', 'ecc': 'algo.eccentricity'}[nm]
                add(nm, 'opencypher', f"CALL {pn}({arg}, '{dr}') YIELD node, " + ("inDegree, outDegree, degree" if nm == 'deg' else "score" if nm != 'ecc' else "eccentricity") + " RETURN node.uid AS u, " + ("inDegree AS i, outDegree AS o, degree AS dg" if nm == 'deg' else "score" if nm != 'ecc' else "eccentricity AS e"), ty=ty, dir=dr)
        if mode != 'neg':
            add('mst', 'opencypher', f"CALL algo.mst({arg}, 'w') YIELD source, target, weight, totalWeight RETURN source.uid AS a, target.uid AS b, weight, totalWeight", ty=ty)
            if n <= 200: add('apsp', 'opencypher', f"CALL algo.apsp({arg}, 'w') YIELD source, target, distance RETURN source.uid AS a, target.uid AS b, distance", ty=ty)
    for dr in ('OUT', 'BOTH'):
        pass
    if n <= 800:
        for _ in range(8):
            s, t = R.randrange(n), R.randrange(n); rt = R.choice(['E1', 'E2']); dr = R.choice(DIRS)
            if mode != 'neg':
                add('kshort', 'opencypher', f"MATCH (a:N {{uid:{s}}}),(b:N {{uid:{t}}}) CALL algo.kShortestPaths(a,b,4,'{rt}','w','{dr}') YIELD path, weight, rank RETURN path, weight, rank", s=s, t=t, dir=dr, ty=(rt,))
    if n <= 200:
        add('btw', 'opencypher', "CALL algo.betweenness({normalized:false}) YIELD node, score RETURN node.uid AS u, score")
    with open(f"{d}/q.jsonl", "w") as f:
        for q in Q: f.write(json.dumps(q) + "\n")
    json.dump(M, open(f"{d}/meta.json", "w"))

# ---------------- checker ----------------
def load(d):
    G = json.load(open(f"{d}/graph.json")); M = json.load(open(f"{d}/meta.json"))
    r2u = dict(l.rstrip("\n").split("\t") for l in open(f"{d}/rid.tsv"))
    out = {}
    for l in open(f"{d}/out.jsonl"):
        r = json.loads(l); out[r["id"]] = r
    return G, M, r2u, out

class Eff:
    def __init__(s, G):
        s.G = G; s.cache = {}
    def trav(s, dr, ty):          # list of (edge_index, a, b, w): traversals a->b
        T = []
        for i, (a, b, t, w) in enumerate(s.G["E"]):
            if ty and t not in ty: continue
            if dr in ('OUT', 'BOTH'): T.append((i, a, b, w))
            if dr == 'IN' or (dr == 'BOTH' and a != b): T.append((i, b, a, w))
        return T
    def graph(s, dr, ty):
        k = (dr, tuple(ty) if ty else None)
        if k not in s.cache:
            g = nx.DiGraph(); g.add_nodes_from(range(s.G["n"]))
            for i, a, b, w in s.trav(dr, ty):
                if g.has_edge(a, b): g[a][b]['w'] = min(g[a][b]['w'], w)
                else: g.add_edge(a, b, w=w)
            s.cache[k] = g
        return s.cache[k]

def close(a, b): return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))

def check(d):
    G, M, r2u, out = load(d); X = Eff(G); n = G["n"]
    res = collections.defaultdict(lambda: [0, 0]); cands = []
    def rec(kind, ok, q, why):
        res[kind][0] += 1
        if not ok: res[kind][1] += 1; cands.append({"kind": kind, "why": why, "meta": q, "qtext": QT[q["id"]]})
    QT = {}
    for l in open(f"{d}/q.jsonl"):
        j = json.loads(l); QT[j["id"]] = j["q"]
    uid = lambda r: int(r2u[r]) if isinstance(r, str) else int(r)
    for sid, m in M.items():
        sid = int(sid); m["id"] = sid; r = out[sid]; kind = m["kind"]; rows = r["rows"]; err = r.get("err")
        if kind in ('wcc', 'scc', 'tri', 'pagerank', 'algo_bfs', 'cy_varlen') or True:
            if err:
                rec(kind, False, m, "error: " + err[:200]); continue
        dr = m.get("dir"); ty = m.get("ty"); s = m.get("s"); t = m.get("t")
        if kind in ('sql_sp', 'sql_dij', 'sql_astar0', 'sql_astar', 'sql_bf'):
            p = rows[0]["p"] if rows else None
            p = [uid(x) for x in p] if p else []
            weighted = kind != 'sql_sp'
            eff = X.graph(dr, ty)
            if weighted:
                try: dist = nx.single_source_bellman_ford_path_length(eff, s, weight='w').get(t) if kind == 'sql_bf' else nx.single_source_dijkstra_path_length(eff.to_undirected() if False else eff, s, weight='w').get(t)
                except Exception as e: dist = None
            else: dist = nx.single_source_shortest_path_length(eff, s).get(t)
            tag = kind + ("_self" if s == t else "")
            if dist is None:
                rec(tag, not p, m, f"nx unreachable, arcade path {p}"); continue
            if not p: rec(tag, False, m, f"nx dist {dist}, arcade empty"); continue
            okp = p[0] == s and p[-1] == t and all(eff.has_edge(a, b) for a, b in zip(p, p[1:]))
            tot = sum(eff[a][b]['w'] for a, b in zip(p, p[1:])) if okp else None
            if not okp: rec(tag, False, m, f"invalid path {p}")
            elif weighted: rec(tag, close(tot, dist), m, f"arcade weight {tot} path {p}, nx {dist}")
            else: rec(tag, len(p) - 1 == dist, m, f"arcade hops {len(p)-1} path {p}, nx {dist}")
        elif kind in ('cy_sp',):
            hop = m["hop"]; eff = X.graph(dr, ty); dist = nx.single_source_shortest_path_length(eff, s).get(t)
            mx = None if hop == '*' else int(hop[3:])
            exp = dist if (dist is not None and (mx is None or dist <= mx)) else None
            if not rows: rec(kind, exp is None, m, f"arcade none, nx {exp}"); continue
            u = rows[0]["u"]; l = rows[0]["l"]
            okp = u[0] == s and u[-1] == t and all(eff.has_edge(a, b) for a, b in zip(u, u[1:])) and l == len(u) - 1
            rec(kind, okp and exp == l, m, f"arcade len {l} nodes {u}, nx {exp}")
        elif kind == 'cy_allsp':
            hop = m["hop"]; T = X.trav(dr, ty); eff = X.graph(dr, ty)
            dist = nx.single_source_shortest_path_length(eff, s); mx = None if hop == '*' else int(hop[3:])
            exp = dist.get(t)
            if exp is not None and mx is not None and exp > mx: exp = None
            cnt = collections.Counter(); cnt[s] = 1
            byd = collections.defaultdict(list)
            for i, a, b, w in T:
                if a in dist and b in dist and dist[b] == dist[a] + 1: byd[dist[b]].append((a, b))
            for k in sorted(byd):
                for a, b in byd[k]: cnt[b] += cnt[a]
            want = cnt[t] if exp is not None else 0
            if want > 5000: continue
            got = len(rows)
            okp = all(x["u"][0] == s and x["u"][-1] == t and len(x["u"]) - 1 == exp and all(eff.has_edge(a, b) for a, b in zip(x["u"], x["u"][1:])) for x in rows)
            rec(kind, got == want and okp, m, f"arcade rows {got} valid={okp}, expected rel-paths {want} len {exp}")
        elif kind in ('algo_dij', 'algo_astar0', 'algo_astar', 'algo_bf'):
            eff = X.graph(dr, ty)
            try: dist = (nx.single_source_bellman_ford_path_length(eff, s, weight='w') if kind == 'algo_bf' else nx.single_source_dijkstra_path_length(eff, s, weight='w')).get(t)
            except Exception: dist = None
            tag = kind + ("_self" if s == t else "")
            if not rows: rec(tag, dist is None, m, f"arcade none, nx {dist}"); continue
            row = rows[0]; w = row["weight"]; nodes = [uid(x) for x in row["path"]["nodes"]]
            if dist is None: rec(tag, False, m, f"nx unreachable, arcade weight {w} nodes {nodes}"); continue
            okp = nodes[0] == s and nodes[-1] == t and all(eff.has_edge(a, b) for a, b in zip(nodes, nodes[1:]))
            tot = sum(eff[a][b]['w'] for a, b in zip(nodes, nodes[1:])) if okp else None
            rec(tag, okp and w is not None and close(w, dist) and close(tot, dist), m, f"arcade weight {w}, path-sum {tot}, nodes {nodes}, nx {dist}")
        elif kind == 'algo_bfs':
            eff = X.graph(dr, ty); dd = nx.single_source_shortest_path_length(eff, s, cutoff=m["md"])
            want = {u: k for u, k in dd.items() if u != s}; got = {x["u"]: x["depth"] for x in rows}
            rec(kind, want == got and len(got) == len(rows), m, f"arcade {len(got)} nodes ({len(rows)} rows), nx {len(want)}; diff {dict(list({k:(want.get(k),got.get(k)) for k in set(want)|set(got) if want.get(k)!=got.get(k)}.items())[:5])}")
        elif kind == 'cy_varlen':
            T = X.trav(dr, ty); adj = collections.defaultdict(list)
            for i, a, b, w in T: adj[a].append((i, b))
            cnt = collections.Counter(); budget = [200000]
            def dfs(v, used, depth):
                budget[0] -= 1
                if depth >= m["lo"]: cnt[v] += 1
                if depth == m["hi"]: return
                for i, b in adj[v]:
                    if i not in used: dfs(b, used | {i}, depth + 1)
            dfs(m["s"], frozenset(), 0)
            if budget[0] <= 0: continue
            got = {x["u"]: x["c"] for x in rows}
            loops = any(a == b for i, a, b, w in T)
            tag = kind + ("_loopgraph" if loops and dr == 'BOTH' else "")
            rec(tag, dict(cnt) == got, m, f"arcade {dict(sorted(got.items())[:6])}, expected {dict(sorted(cnt.items())[:6])}")
        elif kind in ('wcc', 'scc'):
            eff = X.graph('OUT', ty); comps = list(nx.weakly_connected_components(eff) if kind == 'wcc' else nx.strongly_connected_components(eff))
            want = {frozenset(c) for c in comps}; g = collections.defaultdict(set)
            for x in rows: g[x["componentId"]].add(x["u"])
            got = {frozenset(c) for c in g.values()}
            rec(kind, want == got and len(rows) == n, m, f"arcade {len(got)} comps/{len(rows)} rows, nx {len(want)}")
        elif kind == 'tri':
            eff = nx.Graph(); eff.add_nodes_from(range(n))
            for i, a, b, w in X.trav('BOTH', m["ty"]):
                if a != b: eff.add_edge(a, b)
            want = nx.triangles(eff); got = {x["u"]: x["triangles"] for x in rows}
            bad = {u: (want[u], got.get(u)) for u in want if want[u] != got.get(u)}
            rec(kind, not bad and len(rows) == n, m, f"{len(bad)} vertices differ, e.g. {dict(list(bad.items())[:4])}")
        elif kind in ('deg', 'clo', 'har', 'ecc'):
            T = X.trav(dr, ty); eff = X.graph(dr, ty)
            got = {x["u"]: x for x in rows}
            if kind == 'deg':
                o = collections.Counter(); i_ = collections.Counter()
                for e, a, b, w in X.trav('OUT', ty): o[a] += 1; i_[b] += 1
                wi = lambda u: 0 if dr == 'OUT' else i_[u]
                wo = lambda u: 0 if dr == 'IN' else o[u]
                bad = {u: (wi(u), wo(u)) for u in range(n) if u not in got or got[u]["i"] != wi(u) or got[u]["o"] != wo(u) or got[u]["dg"] != wi(u) + wo(u)}
                if dr == 'IN': pass
                rec(kind, not bad and len(rows) == n, m, f"{len(bad)} differ (in,out expected) {dict(list(bad.items())[:3])}, arcade {[(u, got[u]['i'], got[u]['o'], got[u]['dg']) for u in list(bad)[:3] if u in got]}"); continue
            D = {v: nx.single_source_shortest_path_length(eff, v) for v in range(n)}
            if kind == 'ecc':
                want = {v: max(D[v].values()) for v in range(n)}
                bad = {u: (want[u], got[u]["e"] if u in got else None) for u in want if u not in got or got[u]["e"] != want[u]}
                rec(kind, not bad and len(rows) == n, m, f"{len(bad)} differ (nx,arcade) {dict(list(bad.items())[:4])}"); continue
            if kind == 'har': conv = {'A': {v: sum(1 / k for k in D[v].values() if k) / (n - 1) for v in range(n)}}
            else:
                conv = {'A': {v: ((len(D[v]) - 1) / sum(D[v].values()) if sum(D[v].values()) else 0.0) for v in range(n)},
                        'WF': {v: ((len(D[v]) - 1) ** 2 / ((n - 1) * sum(D[v].values())) if sum(D[v].values()) else 0.0) for v in range(n)}}
            okc = [c for c, w in conv.items() if len(rows) == n and all(abs(w[u] - got[u]["score"]) < 1e-9 for u in w if u in got) and all(u in got for u in w)]
            c0 = conv['A']
            rec(kind, bool(okc), m, f"no convention matches; sample arcade {[round(got[u]['score'],5) for u in list(got)[:4]]} nx-A {[round(c0[u],5) for u in list(got)[:4]]}")
        elif kind == 'mst':
            eff = X.graph('BOTH', m["ty"]); ug = nx.Graph(); ug.add_nodes_from(range(n))
            for a, b, dd in eff.edges(data=True):
                if a != b: ug.add_edge(a, b, w=dd['w'])
            T = nx.minimum_spanning_tree(ug, weight='w'); want = sum(dd['w'] for a, b, dd in T.edges(data=True))
            tw = rows[0]["totalWeight"] if rows else 0.0; ssum = sum(x["weight"] for x in rows)
            rec(kind, close(tw, want) and close(ssum, want) and len(rows) == T.number_of_edges(), m, f"arcade total {tw} sum {ssum} rows {len(rows)}, nx {want} edges {T.number_of_edges()}")
        elif kind == 'apsp':
            eff = X.graph('OUT', m["ty"]); want = {(a, b): dd for a in range(n) for b, dd in nx.single_source_dijkstra_path_length(eff, a, weight='w').items() if a != b}
            got = {(x["a"], x["b"]): x["distance"] for x in rows if x["a"] != x["b"] and x["distance"] is not None and x["distance"] < 1e300}
            bad = [(k, want.get(k), got.get(k)) for k in set(want) | set(got) if k not in want or k not in got or not close(want[k], got[k])]
            rec(kind, not bad, m, f"{len(bad)} pairs differ (pair, nx, arcade) {bad[:3]}")
        elif kind == 'kshort':
            eff = X.graph(dr, ty); ws = []
            try:
                for k, pth in enumerate(nx.shortest_simple_paths(eff, s, t, weight='w')):
                    ws.append(sum(eff[a][b]['w'] for a, b in zip(pth, pth[1:])))
                    if k == 3: break
            except nx.NetworkXNoPath: pass
            got = []
            for x in rows:
                nodes = [uid(v) for v in x["path"]["nodes"]]; got.append((x["weight"], nodes))
            gw = [g_[0] for g_ in got]
            okv = all(nd[0] == s and nd[-1] == t and all(eff.has_edge(a, b) for a, b in zip(nd, nd[1:])) and len(set(nd)) == len(nd) for _, nd in got)
            rec(kind if s != t else 'kshort_self', okv and len(gw) == len(ws) and all(close(a, b) for a, b in zip(gw, ws)), m, f"arcade weights {gw} valid={okv}, nx {ws}")
        elif kind == 'btw':
            g1 = nx.MultiGraph(); g1.add_nodes_from(range(n)); g2 = nx.MultiDiGraph(); g2.add_nodes_from(range(n))
            for a, b, t_, w in G["E"]:
                if a != b: g1.add_edge(a, b); g2.add_edge(a, b)
            got = {x["u"]: x["score"] for x in rows}
            conv = {'undirMulti': nx.betweenness_centrality(g1, normalized=False), 'dirMulti': nx.betweenness_centrality(g2, normalized=False),
                    'undirSimple': nx.betweenness_centrality(nx.Graph(g1), normalized=False), 'dirSimple': nx.betweenness_centrality(nx.DiGraph(g2), normalized=False)}
            adj = collections.defaultdict(list)
            for a, b, t_, w in G["E"]:
                if a != b: adj[a].append(b)
            bc = dict.fromkeys(range(n), 0.0)
            for s0 in range(n):
                S = []; P = {v: [] for v in range(n)}; sig = dict.fromkeys(range(n), 0.0); sig[s0] = 1.0; D = {s0: 0}; Q = collections.deque([s0])
                while Q:
                    v = Q.popleft(); S.append(v)
                    for w in adj[v]:
                        if w not in D: D[w] = D[v] + 1; Q.append(w)
                        if D[w] == D[v] + 1: sig[w] += sig[v]; P[w].append(v)
                de = dict.fromkeys(range(n), 0.0)
                while S:
                    w = S.pop()
                    for v in P[w]: de[v] += sig[v] / sig[w] * (1 + de[w])
                    if w != s0: bc[w] += de[w]
            conv['dirMultiplicity'] = bc
            okc = [c for c, w in conv.items() if all(abs(w[u] - got.get(u, -1)) < 1e-6 for u in w)]
            rec(kind, bool(okc), m, f"matches none; arcade sample {[round(got[u],3) for u in list(got)[:4]]}; undirSimple {[round(conv['undirSimple'][u],3) for u in list(got)[:4]]}; dirSimple {[round(conv['dirSimple'][u],3) for u in list(got)[:4]]}")
            print("btw matches", okc)
        elif kind == 'pagerank':
            g = nx.DiGraph(); g.add_nodes_from(range(n))
            for i, a, b, w in X.trav(dr, None) + ([(i, a, a, w) for i, a, b, w in X.trav('OUT', None) if a == b] if dr == 'BOTH' else []):
                if g.has_edge(a, b): g[a][b]['m'] += 1
                else: g.add_edge(a, b, m=1)
            want = nx.pagerank(g, alpha=0.85, tol=1e-14, max_iter=1000, weight='m')
            got = {x["u"]: x["score"] for x in rows}
            md = max(abs(want[u] - got.get(u, -1)) for u in want)
            rec(kind, md < 1e-6, m, f"max abs diff {md:.3g}; sum arcade {sum(got.values()):.6f}")
    json.dump(cands, open(f"{d}/cands.json", "w"), indent=0)
    with open(f"{d}/summary.txt", "w") as f:
        for k in sorted(res): f.write(f"{k}\t{res[k][0]}\t{res[k][1]}\n")
    return res

if __name__ == "__main__":
    if sys.argv[1] == "gen": gen(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), sys.argv[6])
    else:
        for k, (a, b) in sorted(check(sys.argv[2]).items()): print(f"{k}\t{a}\t{b}")

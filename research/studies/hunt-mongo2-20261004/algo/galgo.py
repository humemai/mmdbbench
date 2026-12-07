"""Scenario generator and checker for the documented graph algorithms.
usage: python galgo.py build spec.json | python galgo.py check spec.json results.jsonl
Every scenario builds a tiny graph, runs the documented example verbatim (query id 'doc') and a detailed query (id 'chk') whose rows are
compared with networkx or a hand computation."""
import sys, json, re, glob, math, itertools, os
import networkx as nx

DOCS = os.path.expanduser('~/build-scratch/arcadedb-docs/src/main/asciidoc/reference/graph-algorithms')

def doc_examples():
    out = {}
    for f in sorted(glob.glob(DOCS + '/*.adoc')):
        t = open(f).read()
        secs = re.split(r'\n\[\[(algo-[a-z0-9-]+)\]\]\n=====\s+(.*)\n', t)
        for i in range(1, len(secs), 3):
            sid, body = secs[i], secs[i + 2]
            m = re.search(r'\*Example\*\s*\n\s*\[source,(\w+)\]\n----\n(.*?)\n----', body, re.S)
            if m: out[sid] = m.group(2)
    return out
DOC = doc_examples()

class Sc:
    def __init__(s, name):
        s.name = name; s.vt = []; s.et = []; s.v = []; s.e = []; s.q = []; s.exp = {}
    def V(s, t, **p):
        if t not in s.vt: s.vt.append(t)
        s.v.append({'t': t, 'p': p}); return len(s.v) - 1
    def E(s, t, a, b, **p):
        if t not in s.et: s.et.append(t)
        s.e.append({'t': t, 'a': a, 'b': b, 'p': p})
    def Q(s, id, q, lang='opencypher'): s.q.append({'id': id, 'q': q, 'lang': lang})
    def doc(s, sid, q=None):
        s.Q('doc', q or DOC[sid])
    def spec(s):
        return {'name': s.name, 'vertexTypes': s.vt, 'edgeTypes': s.et, 'vertices': s.v, 'edges': s.e, 'queries': s.q}

SC = []
CHK = {}   # scenario name -> list of check functions(res, sc) -> list of messages

def new(name, doc_id=None):
    s = Sc(name); SC.append(s); CHK[name] = []; return s

def graph(n, edges, vt='Person', et='KNOWS', names=True, **vp):
    return n, edges, vt, et

def mk(name, n, edges, et, vt='Person', directed=True, names=None, weights=None, vprops=None):
    s = new(name)
    for i in range(n):
        p = {'id': i, 'name': (names[i] if names else chr(65 + i) if i < 26 else str(i))}
        if vprops: p.update(vprops(i))
        s.V(vt, **p)
    for k, (a, b) in enumerate(edges):
        p = {}
        if weights: p['weight'] = weights[k]
        s.E(et, a, b, **p)
    return s

def digraph(n, edges):
    G = nx.DiGraph(); G.add_nodes_from(range(n)); G.add_edges_from(edges); return G
def ugraph(n, edges):
    G = nx.Graph(); G.add_nodes_from(range(n)); G.add_edges_from(edges); return G

def P(x):
    return x['nodes'] if isinstance(x, dict) else x

def vi(x): return int(x[1:]) if isinstance(x, str) and x.startswith('v') and x[1:].isdigit() else x

def rows_of(res, sc, qid):
    r = res.get((sc.name, qid))
    return r

def close(a, b, tol=1e-6):
    if a is None or b is None: return a == b
    try:
        a = float(a); b = float(b)
    except Exception: return False
    return abs(a - b) <= tol * max(1.0, abs(b))

def cmp_map(rows, kcol, vcol, exp, tol=1e-6, label=''):
    msgs = []
    got = {}
    for r in rows:
        got.setdefault(vi(r[kcol]), []).append(r[vcol])
    for k, v in exp.items():
        if k not in got: msgs.append(f'{label}missing vertex {k} (expected {v})'); continue
        if len(got[k]) > 1: msgs.append(f'{label}vertex {k} returned {len(got[k])} rows');
        if not close(got[k][0], v, tol): msgs.append(f'{label}vertex {k}: got {got[k][0]} expected {v}')
    for k in got:
        if k not in exp: msgs.append(f'{label}unexpected vertex {k} -> {got[k]}')
    return msgs

def partition_equal(groups_got, groups_exp):
    a = sorted(sorted(g) for g in groups_got); b = sorted(sorted(g) for g in groups_exp)
    return a == b

def groups_from(rows, kcol, gcol):
    d = {}
    for r in rows: d.setdefault(r[gcol], []).append(vi(r[kcol]))
    return list(d.values())

# ------------------------------------------------------------------ centrality
E1 = [(0,1),(1,2),(2,0),(2,3),(3,4),(4,2),(4,5),(5,6),(6,7),(7,5),(1,4),(3,0)]
def c_pagerank():
    s = mk('pagerank', 8, E1, 'KNOWS'); s.doc('algo-page-rank')
    s.Q('chk', "CALL algo.pagerank({dampingFactor: 0.85, maxIterations: 200, tolerance: 1e-12}) YIELD node, score RETURN node, score")
    s.Q('chk_default', "CALL algo.pagerank() YIELD node, score RETURN node, score")
    G = digraph(8, E1); pr = nx.pagerank(G, alpha=0.85, max_iter=1000, tol=1e-14)
    def f(res, sc):
        m = []
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['chk error ' + r['error']]
        m += cmp_map(r['rows'], 'node', 'score', pr, 1e-6, 'pagerank 200 iter: ')
        r = res[(sc.name, 'chk_default')]
        if 'error' not in r:
            m += cmp_map(r['rows'], 'node', 'score', pr, 2e-2, 'pagerank default (20 iter): ')
            tot = sum(x['score'] for x in r['rows'])
            if abs(tot - 1) > 1e-6: m.append(f'pagerank default scores sum to {tot}')
        return m
    CHK['pagerank'].append(f)
    # dangling node
    E2 = E1 + [(7, 8)]
    s = mk('pagerank_dangling', 9, E2, 'KNOWS')
    s.Q('chk', "CALL algo.pagerank({dampingFactor: 0.85, maxIterations: 300, tolerance: 1e-12}) YIELD node, score RETURN node, score")
    G = digraph(9, E2); pr2 = nx.pagerank(G, alpha=0.85, max_iter=1000, tol=1e-14)
    CHK['pagerank_dangling'].append(lambda res, sc: cmp_map(res[(sc.name,'chk')]['rows'], 'node', 'score', pr2, 1e-5, 'dangling: ') if 'rows' in res[(sc.name,'chk')] else [res[(sc.name,'chk')]['error']])
    # weighted
    W = [1, 2, 1, 5, 1, 1, 3, 1, 1, 1, 4, 1]
    s = mk('pagerank_weighted', 8, E1, 'KNOWS', weights=W)
    s.Q('chk', "CALL algo.pagerank({dampingFactor: 0.85, maxIterations: 300, tolerance: 1e-12, weightProperty: 'weight'}) YIELD node, score RETURN node, score")
    G = nx.DiGraph(); G.add_nodes_from(range(8))
    for (a, b), w in zip(E1, W): G.add_edge(a, b, weight=w)
    pr3 = nx.pagerank(G, alpha=0.85, max_iter=1000, tol=1e-14, weight='weight')
    CHK['pagerank_weighted'].append(lambda res, sc: cmp_map(res[(sc.name,'chk')]['rows'], 'node', 'score', pr3, 1e-5, 'weighted: ') if 'rows' in res[(sc.name,'chk')] else [res[(sc.name,'chk')]['error']])
c_pagerank()

E3 = [(0,1),(1,2),(2,3),(3,4),(1,5),(5,3),(0,5),(4,6),(6,7),(2,6)]
def c_betweenness():
    s = mk('betweenness', 8, E3, 'KNOWS'); s.doc('algo-betweenness')
    s.Q('chk', "CALL algo.betweenness({normalized: true}) YIELD node, score RETURN node, score")
    s.Q('chk_raw', "CALL algo.betweenness({normalized: false}) YIELD node, score RETURN node, score")
    G = digraph(8, E3)
    b1 = nx.betweenness_centrality(G, normalized=True); b2 = nx.betweenness_centrality(G, normalized=False)
    def f(res, sc):
        m = []
        for q, e in (('chk', b1), ('chk_raw', b2)):
            r = res[(sc.name, q)]
            m += [q + ' error ' + r['error']] if 'error' in r else cmp_map(r['rows'], 'node', 'score', e, 1e-9, q + ': ')
        return m
    CHK['betweenness'].append(f)
c_betweenness()

# disconnected undirected graph for closeness / harmonic / eccentricity
E4 = [(0,1),(1,2),(2,3),(1,4),(4,5),(6,7),(7,8)]
def c_closeness():
    s = mk('closeness', 9, E4, 'KNOWS'); s.doc('algo-closeness')
    s.Q('chk', "CALL algo.closeness('KNOWS', 'BOTH', true) YIELD node, score RETURN node, score")
    s.Q('chk_raw', "CALL algo.closeness('KNOWS', 'BOTH', false) YIELD node, score RETURN node, score")
    G = ugraph(9, E4)
    e1 = nx.closeness_centrality(G, wf_improved=True)
    # documented: (reachable/sumDist) * (reachable/(n-1)) = nx wf_improved
    e2 = nx.closeness_centrality(G, wf_improved=False)
    def f(res, sc):
        m = []
        r = res[(sc.name, 'chk')]
        m += ['error ' + r['error']] if 'error' in r else cmp_map(r['rows'], 'node', 'score', e1, 1e-9, 'closeness wf: ')
        return m
    CHK['closeness'].append(f)
    s = mk('harmonic', 9, E4, 'KNOWS'); s.doc('algo-harmonic')
    s.Q('chk', "CALL algo.harmonic('KNOWS', 'BOTH', true) YIELD node, score RETURN node, score")
    s.Q('chk_raw', "CALL algo.harmonic('KNOWS', 'BOTH', false) YIELD node, score RETURN node, score")
    h = nx.harmonic_centrality(G)
    def g(res, sc):
        m = []
        r = res[(sc.name, 'chk_raw')]
        m += ['error ' + r['error']] if 'error' in r else cmp_map(r['rows'], 'node', 'score', h, 1e-9, 'harmonic raw: ')
        r = res[(sc.name, 'chk')]
        m += ['error ' + r['error']] if 'error' in r else cmp_map(r['rows'], 'node', 'score', {k: v / 8 for k, v in h.items()}, 1e-9, 'harmonic norm: ')
        return m
    CHK['harmonic'].append(g)
    s = mk('eccentricity', 9, E4, 'ROAD'); s.doc('algo-eccentricity')
    s.Q('chk', "CALL algo.eccentricity('ROAD', 'BOTH') YIELD node, eccentricity, isCenter, isPeripheral RETURN node, eccentricity, isCenter, isPeripheral")
    # per-component eccentricity (reachable only), radius/diameter global per docs
    ecc = {}
    for comp in nx.connected_components(G):
        sub = G.subgraph(comp); ecc.update(nx.eccentricity(sub))
    def e(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        m = cmp_map(r['rows'], 'node', 'eccentricity', ecc, 0, 'eccentricity: ')
        rad = min(ecc.values()); dia = max(ecc.values())
        for x in r['rows']:
            k = vi(x['node'])
            if x['isCenter'] != (ecc[k] == rad): m.append(f'isCenter wrong for {k}: got {x["isCenter"]}, ecc {ecc[k]} radius {rad}')
            if x['isPeripheral'] != (ecc[k] == dia): m.append(f'isPeripheral wrong for {k}: got {x["isPeripheral"]}, ecc {ecc[k]} diameter {dia}')
        return m
    CHK['eccentricity'].append(e)
c_closeness()

def c_degree():
    s = mk('degree', 8, E3, 'FOLLOWS'); s.doc('algo-degree')
    s.Q('chk', "CALL algo.degree('FOLLOWS', 'IN') YIELD node, inDegree, outDegree, degree, score RETURN node, inDegree, outDegree, degree, score")
    s.Q('chk_both', "CALL algo.degree('FOLLOWS', 'BOTH') YIELD node, inDegree, outDegree, degree, score RETURN node, inDegree, outDegree, degree, score")
    s.Q('chk_out', "CALL algo.degree('FOLLOWS', 'OUT') YIELD node, inDegree, outDegree, degree, score RETURN node, inDegree, outDegree, degree, score")
    G = digraph(8, E3)
    def f(res, sc):
        m = []
        for q, mode in (('chk', 'IN'), ('chk_both', 'BOTH'), ('chk_out', 'OUT')):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            for x in r['rows']:
                k = vi(x['node']); ind = G.in_degree(k); outd = G.out_degree(k)
                tot = {'IN': ind, 'OUT': outd, 'BOTH': ind + outd}[mode]
                if x['degree'] != tot: m.append(f'{mode} vertex {k}: degree {x["degree"]} expected {tot}')
                if not close(x['score'], tot / 7): m.append(f'{mode} vertex {k}: score {x["score"]} expected {tot/7}')
                if mode != 'OUT' and x['inDegree'] != ind and mode == 'IN': m.append(f'{mode} vertex {k}: inDegree {x["inDegree"]} expected {ind}')
                if mode == 'BOTH' and (x['inDegree'] != ind or x['outDegree'] != outd): m.append(f'BOTH vertex {k}: in/out {x["inDegree"]}/{x["outDegree"]} expected {ind}/{outd}')
        return m
    CHK['degree'].append(f)
c_degree()

E5 = [(0,1),(1,2),(2,0),(2,3),(3,4),(4,2),(1,4),(4,0)]
def c_eigen():
    s = mk('eigenvector', 5, E5, 'CITES'); s.doc('algo-eigenvector')
    s.Q('chk_in', "CALL algo.eigenvector('CITES', 'IN', 500, 1e-12) YIELD node, score RETURN node, score")
    s.Q('chk_out', "CALL algo.eigenvector('CITES', 'OUT', 500, 1e-12) YIELD node, score RETURN node, score")
    s.Q('chk_both', "CALL algo.eigenvector('CITES', 'BOTH', 500, 1e-12) YIELD node, score RETURN node, score")
    G = digraph(5, E5)
    import numpy as np
    A = nx.to_numpy_array(G, nodelist=range(5))
    def top(M):
        w, v = np.linalg.eig(M); i = np.argmax(w.real); x = np.abs(v[:, i].real); return {k: float(x[k] / x.max()) for k in range(5)}
    # IN: score(i) = sum over in-neighbors j of score(j) -> x = A^T x
    eIN = top(A.T); eOUT = top(A); eBOTH = top(A + A.T)
    def f(res, sc):
        m = []
        for q, e in (('chk_in', eIN), ('chk_out', eOUT), ('chk_both', eBOTH)):
            r = res[(sc.name, q)]
            m += [q + ' error ' + r['error']] if 'error' in r else cmp_map(r['rows'], 'node', 'score', e, 1e-6, q + ': ')
        return m
    CHK['eigenvector'].append(f)
    # HITS
    s = mk('hits', 5, E5, 'LINKS_TO'); s.doc('algo-hits')
    s.Q('chk', "CALL algo.hits('LINKS_TO', 500, 1e-12) YIELD node, hubScore, authorityScore RETURN node, hubScore, authorityScore")
    h, a = nx.hits(G, max_iter=1000, tol=1e-14, normalized=True)
    def hf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        # documented L2 normalisation
        nh = math.sqrt(sum(v * v for v in h.values())); na = math.sqrt(sum(v * v for v in a.values()))
        m = cmp_map(r['rows'], 'node', 'hubScore', {k: v / nh for k, v in h.items()}, 1e-5, 'hub: ')
        m += cmp_map(r['rows'], 'node', 'authorityScore', {k: v / na for k, v in a.items()}, 1e-5, 'authority: ')
        return m
    CHK['hits'].append(hf)
    # Katz
    s = mk('katz', 5, E5, 'FOLLOWS'); s.doc('algo-katz')
    s.Q('chk', "CALL algo.katz('FOLLOWS', 0.1, 500, 1e-12) YIELD nodeId, score RETURN nodeId, score")
    k = nx.katz_centrality(G, alpha=0.1, beta=1.0, max_iter=5000, tol=1e-14, normalized=False)
    mx = max(k.values())
    CHK['katz'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else cmp_map(res[(sc.name,'chk')]['rows'], 'nodeId', 'score', {a_: b_ / mx for a_, b_ in k.items()}, 1e-6, 'katz: '))
c_eigen()

def c_ppr():
    NM = ['Alice','Bob','Carol','Dave','Eve','Frank','Grace','Heidi']
    s = mk('ppr', 8, E1, 'KNOWS', names=NM); s.doc('algo-personalized-page-rank')
    s.Q('chk', "MATCH (s:Person {name:'Alice'}) CALL algo.personalizedPageRank(s, 'KNOWS', 0.85, 500, 1e-13) YIELD nodeId, score RETURN nodeId, score")
    G = digraph(8, E1)
    pp = nx.pagerank(G, alpha=0.85, personalization={0: 1}, max_iter=2000, tol=1e-14)
    CHK['ppr'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else cmp_map(res[(sc.name,'chk')]['rows'], 'nodeId', 'score', pp, 1e-5, 'ppr: '))
    s.Q('chk_multi', "MATCH (a:Person {name:'Alice'}), (c:Person {name:'Carol'}) CALL algo.personalizedPageRank([[a, 3], c], 'KNOWS', 0.85, 500, 1e-13) YIELD nodeId, score RETURN nodeId, score")
    pp2 = nx.pagerank(G, alpha=0.85, personalization={0: 3, 2: 1}, max_iter=2000, tol=1e-14)
    CHK['ppr'].append(lambda res, sc: ['error ' + res[(sc.name,'chk_multi')]['error']] if 'error' in res[(sc.name,'chk_multi')] else cmp_map(res[(sc.name,'chk_multi')]['rows'], 'nodeId', 'score', pp2, 1e-5, 'ppr weighted pairs: '))
    # ArticleRank
    s = mk('articlerank', 8, E1, 'KNOWS'); s.doc('algo-article-rank')
    s.Q('chk', "CALL algo.articlerank({dampingFactor: 0.85, maxIterations: 500, tolerance: 1e-14}) YIELD node, score RETURN node, score")
    n = 8; outd = {i: G.out_degree(i) for i in range(n)}; avg = sum(outd.values()) / n
    x = {i: 1.0 / n for i in range(n)}
    for _ in range(2000):
        nx_ = {i: (1 - 0.85) / n + 0.85 * sum(x[v] / (outd[v] + avg) for v in G.predecessors(i)) for i in range(n)}
        x = nx_
    CHK['articlerank'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else cmp_map(res[(sc.name,'chk')]['rows'], 'node', 'score', x, 1e-5, 'articlerank: '))
c_ppr()

def c_vote():
    E = [(0,1),(0,2),(0,3),(1,2),(3,4),(4,5),(4,6),(5,6),(6,7),(7,8),(8,9),(7,9),(2,5)]
    s = mk('voterank', 10, E, 'KNOWS'); s.doc('algo-vote-rank')
    s.Q('chk', "CALL algo.voteRank('KNOWS', 4) YIELD nodeId, rank RETURN nodeId, rank ORDER BY rank")
    G = ugraph(10, E)
    vr = nx.voterank(G, 4)
    def f(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = [vi(x['nodeId']) for x in sorted(r['rows'], key=lambda x: x['rank'])]
        return [] if got == vr else [f'voteRank order got {got} networkx {vr} (tie-breaking may differ)']
    CHK['voterank'].append(f)
c_vote()

# ------------------------------------------------------------------ community detection
def two_cliques():
    # two K4 joined by one edge, plus a separate triangle
    E = []
    for grp in ([0,1,2,3], [4,5,6,7]):
        E += list(itertools.combinations(grp, 2))
    E += [(3, 4)]
    E += [(8, 9), (9, 10), (8, 10)]
    return 11, E
def c_wcc():
    n, E = two_cliques()
    s = mk('wcc', n, E, 'CONNECTED_TO'); s.doc('algo-wcc')
    s.Q('chk', "CALL algo.wcc('CONNECTED_TO') YIELD node, componentId RETURN node, componentId")
    Gw = ugraph(n, E)
    def f(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        g = groups_from(r['rows'], 'node', 'componentId')
        m = [] if partition_equal(g, [list(c) for c in nx.connected_components(Gw)]) else [f'wcc partition {sorted(map(sorted,g))}']
        ids = sorted(set(x['componentId'] for x in r['rows']))
        if ids != list(range(len(ids))): m.append(f'component ids not sequential 0-based: {ids}')
        return m
    CHK['wcc'].append(f)
    # directed edges: wcc must ignore direction
    E2 = [(0,1),(2,1),(2,3),(4,3),(5,6)]
    s = mk('wcc_dir', 7, E2, 'CONNECTED_TO')
    s.Q('chk', "CALL algo.wcc('CONNECTED_TO') YIELD node, componentId RETURN node, componentId")
    Gwd = nx.DiGraph(); Gwd.add_nodes_from(range(7)); Gwd.add_edges_from(E2)
    CHK['wcc_dir'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else ([] if partition_equal(groups_from(res[(sc.name,'chk')]['rows'], 'node', 'componentId'), [list(c) for c in nx.weakly_connected_components(Gwd)]) else ['wcc_dir partition wrong']))
    # scc
    E3 = [(0,1),(1,2),(2,0),(2,3),(3,4),(4,5),(5,3),(5,6),(7,7),(8,9)]
    s = mk('scc', 10, E3, 'DEPENDS_ON'); s.doc('algo-scc')
    s.Q('chk', "CALL algo.scc('DEPENDS_ON') YIELD node, componentId RETURN node, componentId")
    Gsc = digraph(10, E3)
    def sf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        g = groups_from(r['rows'], 'node', 'componentId')
        return [] if partition_equal(g, [list(c) for c in nx.strongly_connected_components(Gsc)]) else [f'scc partition {sorted(map(sorted,g))} expected {sorted(map(sorted,nx.strongly_connected_components(Gsc)))}']
    CHK['scc'].append(sf)
c_wcc()

def q_of_partition(G, comm):
    return nx.community.modularity(G, [set(c) for c in comm])

def c_comm():
    n, E = two_cliques()
    G = ugraph(n, E)
    # louvain
    s = mk('louvain', n, E, 'KNOWS', vprops=lambda i: {'weight_v': 1}); s.doc('algo-louvain')
    s.Q('chk', "CALL algo.louvain({maxIterations: 50}) YIELD node, communityId, modularity RETURN node, communityId, modularity")
    def lf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        g = groups_from(r['rows'], 'node', 'communityId')
        q = q_of_partition(G, g)
        m = []
        reported = r['rows'][0]['modularity'] if r['rows'] else None
        if reported is None or abs(reported - q) > 1e-6: m.append(f'louvain reported modularity {reported} but the returned partition has {q} (networkx)')
        best = q_of_partition(G, [list(c) for c in nx.community.louvain_communities(G, seed=1)])
        if q < best - 1e-9: m.append(f'louvain modularity {q:.4f} below networkx louvain {best:.4f}')
        return m
    CHK['louvain'].append(lf)
    s = mk('leiden', n, E, 'KNOWS'); s.doc('algo-leiden')
    s.Q('chk', "CALL algo.leiden('KNOWS', 20, 1.0) YIELD nodeId, community RETURN nodeId, community")
    def ldf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        g = groups_from(r['rows'], 'nodeId', 'community')
        q = q_of_partition(G, g); best = q_of_partition(G, [list(c) for c in nx.community.louvain_communities(G, seed=1)])
        m = []
        if len(r['rows']) != n: m.append(f'leiden returned {len(r["rows"])} rows for {n} vertices')
        if q < best - 0.02: m.append(f'leiden modularity {q:.4f} vs networkx louvain {best:.4f}; partition {sorted(map(sorted,g))}')
        return m
    CHK['leiden'].append(ldf)
    s = mk('labelprop', n, E, 'KNOWS'); s.doc('algo-label-propagation', "CALL algo.labelpropagation({maxIterations: 20, direction: 'OUT'})\nYIELD node, communityId\nRETURN communityId, count(node) AS size ORDER BY size DESC")
    s.Q('chk', "CALL algo.labelpropagation({maxIterations: 20, direction: 'BOTH'}) YIELD node, communityId RETURN node, communityId")
    def lpf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        g = groups_from(r['rows'], 'node', 'communityId')
        # labels cannot cross connected components
        comp = {v: i for i, c in enumerate(nx.connected_components(G)) for v in c}
        m = []
        for grp in g:
            if len({comp[v] for v in grp}) > 1: m.append(f'label propagation puts vertices of different components together: {sorted(grp)}')
        if len(r['rows']) != n: m.append(f'{len(r["rows"])} rows for {n} vertices')
        return m
    CHK['labelprop'].append(lpf)
    # hierarchical clustering
    s = mk('hier', n, E, 'SIMILAR_TO'); s.doc('algo-hierarchical-clustering')
    s.Q('chk', "CALL algo.hierarchicalClustering('SIMILAR_TO', 3) YIELD nodeId, cluster RETURN nodeId, cluster")
    def hf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        k = len({x['cluster'] for x in r['rows']})
        return [] if k == 3 else [f'asked 3 clusters, got {k}: {sorted(map(sorted, groups_from(r["rows"], "nodeId", "cluster")))}']
    CHK['hier'].append(hf)
    # slpa
    s = mk('slpa', n, E, 'KNOWS'); s.doc('algo-slpa')
    CHK['slpa'] = []
    # maxKCut
    s = mk('maxkcut', n, E, 'KNOWS'); s.doc('algo-max-k-cut')
    s.Q('chk', "CALL algo.maxKCut(3, {restarts: 10, seed: 42}) YIELD node, community, cutWeight RETURN node, community, cutWeight")
    def kf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        comm = {vi(x['node']): x['community'] for x in r['rows']}
        cut = sum(1 for a, b in E if comm[a] != comm[b])
        rep = r['rows'][0]['cutWeight']
        m = []
        if abs(rep - cut) > 1e-9: m.append(f'maxKCut reports cutWeight {rep} but the returned partition cuts {cut} edges')
        if any(not (0 <= c < 3) for c in comm.values()): m.append('community out of [0,k-1]')
        return m
    CHK['maxkcut'].append(kf)
c_comm()

# community quality
def c_quality():
    n, E = two_cliques()
    comm = [0,0,0,0,1,1,1,1,2,2,2]
    s = mk('modularity', n, E, 'KNOWS', vprops=lambda i: {'community': comm[i]}); s.doc('algo-modularity-score')
    G = ugraph(n, E)
    q = nx.community.modularity(G, [{i for i in range(n) if comm[i] == c} for c in range(3)])
    def f(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        x = r['rows'][0]; m = []
        if abs(x['modularity'] - q) > 1e-9: m.append(f'modularity {x["modularity"]} expected {q}')
        if x['communities'] != 3: m.append(f'communities {x["communities"]} expected 3')
        if x['edgeCount'] != len(E): m.append(f'edgeCount {x["edgeCount"]} expected {len(E)}')
        return m
    CHK['modularity'].append(f)
    s = mk('conductance', n, E, 'KNOWS', vprops=lambda i: {'community': comm[i]}); s.doc('algo-conductance')
    s.Q('chk', "CALL algo.conductance('community', 'KNOWS') YIELD community, conductance, internalEdges, boundaryEdges, nodeCount RETURN community, conductance, internalEdges, boundaryEdges, nodeCount")
    def cf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        m = []
        for x in r['rows']:
            c = x['community']; S = {i for i in range(n) if comm[i] == c}
            cut = nx.cut_size(G, S); vol = sum(d for _, d in G.degree(S)); volr = 2 * len(E) - vol
            exp = cut / min(vol, volr) if min(vol, volr) else 0.0
            if abs(x['conductance'] - exp) > 1e-9: m.append(f'community {c}: conductance {x["conductance"]} expected {exp}')
            internal = G.subgraph(S).number_of_edges()
            if x['internalEdges'] != internal: m.append(f'community {c}: internalEdges {x["internalEdges"]} expected {internal}')
            if x['boundaryEdges'] != cut: m.append(f'community {c}: boundaryEdges {x["boundaryEdges"]} expected {cut}')
            if x['nodeCount'] != len(S): m.append(f'community {c}: nodeCount {x["nodeCount"]} expected {len(S)}')
        if len(r['rows']) != 3: m.append(f'{len(r["rows"])} communities returned, expected 3')
        return m
    CHK['conductance'].append(cf)
    # graph summary
    s = new('graphsummary')
    for i in range(7): s.V('Person', name=str(i))
    s.V('Robot', name='r')
    for a, b in [(0,1),(1,2),(2,0),(3,4)]: s.E('KNOWS', a, b)
    s.E('KNOWS', 5, 5)
    s.doc('algo-graph-summary')
    s.Q('chk', "CALL algo.graphSummary('KNOWS', 'Person') YIELD nodeCount, edgeCount, avgDegree, maxDegree, minDegree, density, isolatedNodes, selfLoops RETURN *")
    s.Q('chk_all', "CALL algo.graphSummary() YIELD nodeCount, edgeCount, avgDegree, maxDegree, minDegree, density, isolatedNodes, selfLoops RETURN *")
    def gf(res, sc):
        m = []
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        x = r['rows'][0]
        # Person vertices 0..6, KNOWS edges among them: 4 normal + 1 self loop. Undirected degree (self loop counted once or twice?) report as is.
        exp = {'nodeCount': 7, 'edgeCount': 5, 'isolatedNodes': 1, 'selfLoops': 1}
        for k, v in exp.items():
            if x[k] != v: m.append(f'graphSummary {k}: got {x[k]} expected {v}')
        m.append('info: graphSummary row ' + json.dumps(x))
        return m
    CHK['graphsummary'].append(gf)
c_quality()

# ------------------------------------------------------------------ structural analysis
def c_struct():
    E = [(0,1),(1,2),(2,0),(2,3),(3,4),(4,5),(5,3),(5,6),(6,7),(8,9)]
    G = ugraph(10, E)
    s = mk('kcore', 10, E, 'KNOWS'); s.doc('algo-k-core')
    s.Q('chk', "CALL algo.kcore('KNOWS') YIELD node, coreNumber RETURN node, coreNumber")
    cn = nx.core_number(G)
    CHK['kcore'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else cmp_map(res[(sc.name,'chk')]['rows'], 'node', 'coreNumber', cn, 0, 'kcore: '))
    s = mk('triangles', 10, E + [(0,3),(1,3)], 'KNOWS'); s.doc('algo-triangle-count')
    s.Q('chk', "CALL algo.triangleCount('KNOWS') YIELD node, triangles, clusteringCoefficient RETURN node, triangles, clusteringCoefficient")
    G2 = ugraph(10, E + [(0,3),(1,3)])
    tr = nx.triangles(G2); cc = nx.clustering(G2)
    def tf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        return cmp_map(r['rows'], 'node', 'triangles', tr, 0, 'triangles: ') + cmp_map(r['rows'], 'node', 'clusteringCoefficient', cc, 1e-9, 'clusteringCoefficient: ')
    CHK['triangles'].append(tf)
    s = mk('articulation', 10, E, 'CONNECTED_TO'); s.doc('algo-articulation-points')
    ap = set(nx.articulation_points(G))
    def af(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        got = {vi(x['node']) for x in r['rows']}
        return [] if got == ap else [f'articulation points got {sorted(got)} expected {sorted(ap)}']
    CHK['articulation'].append(af)
    s = mk('bridges', 10, E, 'LINK'); s.doc('algo-bridges')
    br = {frozenset(e) for e in nx.bridges(G)}
    def bf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        got = {frozenset((vi(x['source']), vi(x['target']))) for x in r['rows']}
        m = [] if got == br else [f'bridges got {sorted(map(sorted,got))} expected {sorted(map(sorted,br))}']
        if len(r['rows']) != len(got): m.append('duplicate bridge rows')
        return m
    CHK['bridges'].append(bf)
    # directed variant of bridges / articulation: edge direction must not matter for undirected structure
    s = mk('bridges_rev', 10, [(b, a) if i % 2 else (a, b) for i, (a, b) in enumerate(E)], 'LINK')
    s.Q('chk', "CALL algo.bridges('LINK') YIELD source, target RETURN source, target")
    s.Q('chk_ap', "CALL algo.articulationPoints('LINK') YIELD node RETURN node")
    def bf2(res, sc):
        m = []
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = {frozenset((vi(x['source']), vi(x['target']))) for x in r['rows']}
        if got != br: m.append(f'bridges with mixed edge directions: got {sorted(map(sorted,got))} expected {sorted(map(sorted,br))}')
        r = res[(sc.name, 'chk_ap')]
        got = {vi(x['node']) for x in r['rows']}
        if got != ap: m.append(f'articulation points with mixed edge directions: got {sorted(got)} expected {sorted(ap)}')
        return m
    CHK['bridges_rev'].append(bf2)
    # MST
    ws = [4, 1, 3, 2, 7, 5, 6, 1, 2, 9]
    WE = [(0,1),(1,2),(2,0),(2,3),(3,4),(4,5),(5,3),(5,6),(6,7),(8,9)]
    s = mk('mst', 10, WE, 'CABLE');
    s.e = []
    for (a, b), w in zip(WE, ws): s.E('CABLE', a, b, cost=w)
    s.doc('algo-mst')
    Gw = nx.Graph(); Gw.add_nodes_from(range(10))
    for (a, b), w in zip(WE, ws): Gw.add_edge(a, b, weight=w)
    Tm = nx.minimum_spanning_tree(Gw); tw = sum(d['weight'] for _, _, d in Tm.edges(data=True))
    def mf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        tot = sum(x['weight'] for x in r['rows']); m = []
        if abs(tot - tw) > 1e-9: m.append(f'mst weight {tot} expected {tw}')
        if r['rows'] and abs(r['rows'][0]['totalWeight'] - tw) > 1e-9: m.append(f'totalWeight {r["rows"][0]["totalWeight"]} expected {tw}')
        if len(r['rows']) != Tm.number_of_edges(): m.append(f'{len(r["rows"])} mst edges expected {Tm.number_of_edges()}')
        return m
    CHK['mst'].append(mf)
    # topological sort
    D = [(0,1),(0,2),(1,3),(2,3),(3,4),(5,6),(6,5),(6,7),(8,8)]
    s = mk('toposort', 9, D, 'DEPENDS_ON'); s.doc('algo-topological-sort')
    s.Q('chk', "CALL algo.topologicalSort('DEPENDS_ON') YIELD node, order RETURN node, order")
    Gd = digraph(9, D)
    def tsf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        o = {vi(x['node']): x['order'] for x in r['rows']}; m = []
        cyc = {n for c in nx.strongly_connected_components(Gd) if len(c) > 1 or any(Gd.has_edge(v, v) for v in c) for n in c}
        for a, b in D:
            if a in cyc or b in cyc: continue
            if not o[a] < o[b]: m.append(f'edge {a}->{b} but order {o[a]} >= {o[b]}')
        for v in range(9):
            if (v in cyc) != (o[v] == -1) and not (v in cyc and o[v] == -1):
                # nodes downstream of a cycle also cannot be emitted by Kahn: info
                pass
        for v in cyc:
            if o[v] != -1: m.append(f'vertex {v} is on a cycle but order is {o[v]}')
        # downstream of a cycle (7) cannot be placed by Kahn either
        return m
    CHK['toposort'].append(tsf)
    # bipartite
    s = mk('bipartite', 8, [(0,4),(0,5),(1,5),(2,6),(3,6),(3,7)], 'CONNECTS'); s.doc('algo-bipartite')
    s.Q('chk', "CALL algo.bipartite('CONNECTS') YIELD node, partition, isBipartite RETURN node, partition, isBipartite")
    s2 = mk('bipartite_odd', 6, [(0,1),(1,2),(2,0),(3,4),(4,5)], 'CONNECTS')
    s2.Q('chk', "CALL algo.bipartite('CONNECTS') YIELD node, partition, isBipartite RETURN node, partition, isBipartite")
    def bpf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        m = []
        if not all(x['isBipartite'] is True for x in r['rows']): m.append('bipartite graph reported isBipartite false')
        part = {vi(x['node']): x['partition'] for x in r['rows']}
        for a, b in [(0,4),(0,5),(1,5),(2,6),(3,6),(3,7)]:
            if part[a] == part[b]: m.append(f'edge {a}-{b} inside one partition')
        return m
    CHK['bipartite'].append(bpf)
    CHK['bipartite_odd'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else ([] if all(x['isBipartite'] is False for x in res[(sc.name,'chk')]['rows']) else ['odd cycle graph reported isBipartite true']))
    # graph coloring
    CE = [(0,1),(1,2),(2,0),(2,3),(3,4),(4,5),(5,3)]
    s = mk('coloring', 6, CE, 'CONFLICTS_WITH'); s.doc('algo-graph-coloring')
    s.Q('chk', "CALL algo.graphColoring('CONFLICTS_WITH') YIELD node, color, chromaticNumber RETURN node, color, chromaticNumber")
    def cf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        col = {vi(x['node']): x['color'] for x in r['rows']}; m = []
        for a, b in CE:
            if col[a] == col[b]: m.append(f'adjacent {a},{b} share color {col[a]}')
        k = len(set(col.values()))
        if r['rows'] and r['rows'][0]['chromaticNumber'] != k: m.append(f'chromaticNumber {r["rows"][0]["chromaticNumber"]} but {k} colors used')
        return m
    CHK['coloring'].append(cf)
    # cycle detection
    s = mk('cycles', 9, D, 'DEPENDS_ON'); s.doc('algo-cycle-detection')
    s.Q('chk', "CALL algo.cycleDetection('DEPENDS_ON') YIELD node, inCycle, hasCycle RETURN node, inCycle, hasCycle")
    def cyf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        m = []
        cyc = {n for c in nx.strongly_connected_components(Gd) if len(c) > 1 or any(Gd.has_edge(v, v) for v in c) for n in c}
        for x in r['rows']:
            v = vi(x['node'])
            if x['inCycle'] != (v in cyc): m.append(f'vertex {v}: inCycle {x["inCycle"]} expected {v in cyc}')
            if x['hasCycle'] is not True: m.append('hasCycle not true')
        return m
    CHK['cycles'].append(cyf)
    s = mk('cycles_dag', 5, [(0,1),(1,2),(0,3),(3,2),(2,4)], 'DEPENDS_ON')
    s.Q('chk', "CALL algo.cycleDetection('DEPENDS_ON') YIELD node, inCycle, hasCycle RETURN node, inCycle, hasCycle")
    CHK['cycles_dag'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else ([] if all(x['hasCycle'] is False and x['inCycle'] is False for x in res[(sc.name,'chk')]['rows']) else ['DAG reported a cycle']))
    # densest subgraph
    s = mk('densest', 10, E + [(0,3),(1,3)], 'KNOWS'); s.doc('algo-densest-subgraph')
    G3 = ugraph(10, E + [(0,3),(1,3)])
    def best_density():
        b = 0; arg = None
        for k in range(1, 11):
            for S in itertools.combinations(range(10), k):
                d = G3.subgraph(S).number_of_edges() / k
                if d > b: b, arg = d, S
        return b, arg
    bd, barg = best_density()
    def df(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        S = [vi(x['node']) for x in r['rows'] if x['inDenseSubgraph']]
        d = G3.subgraph(S).number_of_edges() / max(len(S), 1)
        m = []
        rep = r['rows'][0]['density']
        if abs(rep - d) > 1e-9: m.append(f'reported density {rep} but flagged set {sorted(S)} has edges/nodes {d}')
        if d < bd / 2 - 1e-9: m.append(f'density {d} is below the 2-approximation bound {bd/2} (optimum {bd})')
        return m
    CHK['densest'].append(df)
    # cliques
    s = mk('clique', 10, E + [(0,3),(1,3)], 'KNOWS'); s.doc('algo-clique')
    s.Q('chk', "CALL algo.clique('KNOWS', 3) YIELD clique, size RETURN clique, size")
    s.Q('chk2', "CALL algo.clique('KNOWS', 2) YIELD clique, size RETURN clique, size")
    def clf(res, sc):
        m = []
        for q, ms in (('chk', 3), ('chk2', 2)):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            got = {frozenset(vi(v) for v in x['clique']) for x in r['rows']}
            exp = {frozenset(c) for c in nx.find_cliques(G3) if len(c) >= ms}
            if got != exp: m.append(f'minSize {ms}: got {sorted(map(sorted,got))} expected {sorted(map(sorted,exp))}')
            for x in r['rows']:
                if x['size'] != len(x['clique']): m.append('size mismatch')
        return m
    CHK['clique'].append(clf)
    # k-truss
    s = mk('ktruss', 10, E + [(0,3),(1,3)], 'KNOWS'); s.doc('algo-k-truss')
    s.Q('chk', "CALL algo.kTruss('KNOWS', 3) YIELD nodeId, trussNumber RETURN nodeId, trussNumber")
    s.Q('chk4', "CALL algo.kTruss('KNOWS', 4) YIELD nodeId, trussNumber RETURN nodeId, trussNumber")
    tn = {v: 2 for v in range(10)}
    for k in range(3, 8):
        T = nx.k_truss(G3, k)
        for v in T.nodes():
            if T.degree(v) > 0: tn[v] = k
    def kf(res, sc):
        m = []
        for q in ('chk', 'chk4'):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            got = {vi(x['nodeId']): x['trussNumber'] for x in r['rows']}
            m.append(f'info {q}: rows {sorted(got.items())} ; networkx max-truss per vertex {sorted(tn.items())}')
        return m
    CHK['ktruss'].append(kf)
    # biconnected
    s = mk('biconn', 10, E, 'ROAD'); s.doc('algo-biconnected-components')
    s.Q('chk', "CALL algo.biconnectedComponents('ROAD') YIELD node, componentId RETURN node, componentId")
    bc = [set(c) for c in nx.biconnected_components(G)]
    def bcf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        d = {}
        for x in r['rows']: d.setdefault(x['componentId'], set()).add(vi(x['node']))
        got = sorted(sorted(c) for c in d.values()); exp = sorted(sorted(c) for c in bc)
        return [] if got == exp else [f'biconnected components got {got} expected {exp}']
    CHK['biconn'].append(bcf)
    # local clustering
    s = mk('lcc', 10, E + [(0,3),(1,3)], 'KNOWS'); s.doc('algo-local-clustering-coefficient')
    s.Q('chk', "CALL algo.localClusteringCoefficient('KNOWS') YIELD node, localClusteringCoefficient RETURN node, localClusteringCoefficient")
    CHK['lcc'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else cmp_map(res[(sc.name,'chk')]['rows'], 'node', 'localClusteringCoefficient', nx.clustering(G3), 1e-9, 'lcc: '))
    # bipartite matching
    ME = [(0,5),(0,6),(1,5),(2,6),(2,7),(3,7),(4,7)]
    s = mk('matching', 8, ME, 'ASSIGNED_TO'); s.doc('algo-bipartite-matching')
    s.Q('chk', "CALL algo.bipartiteMatching('ASSIGNED_TO') YIELD node1, node2, matchingSize RETURN node1, node2, matchingSize")
    Gm = nx.Graph(); Gm.add_edges_from(ME)
    mm = nx.bipartite.maximum_matching(Gm, top_nodes={0,1,2,3,4}); msz = len(mm) // 2
    def mf2(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        pairs = [(vi(x['node1']), vi(x['node2'])) for x in r['rows']]
        m = []
        if len(pairs) != msz: m.append(f'matching has {len(pairs)} pairs, maximum is {msz}')
        for a, b in pairs:
            if (a, b) not in ME and (b, a) not in ME: m.append(f'pair {a},{b} is not an edge')
        if len({a for a, _ in pairs}) != len(pairs) or len({b for _, b in pairs}) != len(pairs): m.append('a vertex is matched twice')
        if r['rows'] and r['rows'][0]['matchingSize'] != len(pairs): m.append(f'matchingSize {r["rows"][0]["matchingSize"]} but {len(pairs)} rows')
        return m
    CHK['matching'].append(mf2)
c_struct()

# ------------------------------------------------------------------ path finding
CITIES = ['Rome', 'Berlin', 'Milan', 'Paris', 'Naples', 'London', 'Madrid', 'Vienna']
RE = [(0,2,480),(2,3,850),(0,4,230),(2,1,850),(3,1,1050),(0,7,1100),(7,1,520),(3,5,460),(6,3,1270),(4,2,780),(2,7,860)]
def c_paths():
    names = CITIES
    # directed roads with distance and km, lat/lon
    s = new('dijkstra')
    for i, nm in enumerate(names): s.V('City', name=nm, lat=40.0 + i, lon=10.0 + 2 * i)
    for a, b, w in RE: s.E('ROAD', a, b, distance=float(w), km=float(w))
    s.doc('algo-dijkstra')
    s.Q('chk_out', "MATCH (src:City {name:'Rome'}), (dst:City {name:'Berlin'}) CALL algo.dijkstra(src, dst, 'ROAD', 'distance', 'OUT') YIELD path, weight RETURN path, weight")
    s.Q('chk_both', "MATCH (src:City {name:'Rome'}), (dst:City {name:'Berlin'}) CALL algo.dijkstra(src, dst, 'ROAD', 'distance') YIELD path, weight RETURN path, weight")
    s.Q('chk_in', "MATCH (src:City {name:'Berlin'}), (dst:City {name:'Rome'}) CALL algo.dijkstra(src, dst, 'ROAD', 'distance', 'IN') YIELD path, weight RETURN path, weight")
    s.Q('chk_all', "MATCH (src:City {name:'Rome'}), (dst:City {name:'Berlin'}) CALL algo.dijkstra(src, dst, '', 'distance', 'OUT') YIELD path, weight RETURN path, weight")
    s.Q('chk_none', "MATCH (src:City {name:'London'}), (dst:City {name:'Rome'}) CALL algo.dijkstra(src, dst, 'ROAD', 'distance', 'OUT') YIELD path, weight RETURN path, weight")
    G = nx.DiGraph(); G.add_nodes_from(range(8))
    for a, b, w in RE:
        if G.has_edge(a, b): G[a][b]['weight'] = min(G[a][b]['weight'], w)
        else: G.add_edge(a, b, weight=w)
    U = nx.Graph(); U.add_nodes_from(range(8))
    for a, b, w in RE:
        if U.has_edge(a, b): U[a][b]['weight'] = min(U[a][b]['weight'], w)
        else: U.add_edge(a, b, weight=w)
    def df(res, sc):
        m = []
        def path_ok(r, g, s_, t_, label, rev=False):
            if 'error' in r: m.append(label + ' error ' + r['error']); return
            if not r['rows']:
                if nx.has_path(g, s_, t_): m.append(f'{label}: no row but a path exists')
                return
            x = r['rows'][0]
            p = [vi(v) for v in P(x['path'])]
            if p[0] != s_ or p[-1] != t_: m.append(f'{label}: path {p} does not run {s_} to {t_}')
            exp = nx.dijkstra_path_length(g, s_, t_, weight='weight')
            if abs(x['weight'] - exp) > 1e-9: m.append(f'{label}: weight {x["weight"]} expected {exp} (path {p})')
            # the path must be a real path with that cost
            tot = 0
            for a, b in zip(p, p[1:]):
                if g.has_edge(a, b): tot += g[a][b]['weight']
                else: m.append(f'{label}: {a}->{b} not an edge'); return
            if abs(tot - x['weight']) > 1e-9: m.append(f'{label}: path cost {tot} != reported {x["weight"]}')
        path_ok(res[(sc.name, 'chk_out')], G, 0, 1, 'OUT')
        path_ok(res[(sc.name, 'chk_both')], U, 0, 1, 'BOTH')
        path_ok(res[(sc.name, 'chk_all')], G, 0, 1, 'all types')
        r = res[(sc.name, 'chk_in')]
        path_ok(r, G.reverse(), 1, 0, 'IN')
        r = res[(sc.name, 'chk_none')]
        if 'rows' in r and r['rows']: m.append('path returned between unreachable pair: ' + json.dumps(r['rows']))
        return m
    CHK['dijkstra'].append(df)
    # A*
    s = new('astar')
    for i, nm in enumerate(names): s.V('City', name=nm, lat=40.0 + i, lon=10.0 + 2 * i)
    for a, b, w in RE: s.E('ROAD', a, b, km=float(w))
    s.doc('algo-astar')
    s.Q('chk_h', "MATCH (src:City {name:'Rome'}), (dst:City {name:'Berlin'}) CALL algo.astar(src, dst, 'ROAD', 'km', 'lat', 'lon') YIELD path, weight RETURN path, weight")
    s.Q('chk_plain', "MATCH (src:City {name:'Rome'}), (dst:City {name:'Berlin'}) CALL algo.astar(src, dst, 'ROAD', 'km') YIELD path, weight RETURN path, weight")
    def af(res, sc):
        m = []
        exp = nx.dijkstra_path_length(U, 0, 1, weight='weight')
        for q in ('chk_h', 'chk_plain'):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            if not r['rows']: m.append(q + ': no row'); continue
            if abs(r['rows'][0]['weight'] - exp) > 1e-9: m.append(f'{q}: weight {r["rows"][0]["weight"]} path {[vi(v) for v in r["rows"][0]["path"]]} expected {exp}')
        return m
    CHK['astar'].append(af)
    # Bellman-Ford
    BE = [(0,1,4),(0,2,5),(1,3,-3),(2,3,2),(3,4,2),(1,4,6),(4,2,-1)]
    s = new('bellman')
    for i in range(1, 7): s.V('Account', id=i)
    for a, b, w in BE: s.E('TRANSFER', a, b, cost=float(w))
    s.doc('algo-bellman-ford', "MATCH (a:Account {id:1}), (b:Account {id:5})\nCALL algo.bellmanford(a, b, 'TRANSFER', 'cost')\nYIELD path, weight, negativeCycle\nRETURN path, weight, negativeCycle")
    Gb = nx.DiGraph()
    for a, b, w in BE: Gb.add_edge(a, b, weight=w)
    def bf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        m = []
        try:
            exp = nx.bellman_ford_path_length(Gb, 0, 4); neg = False
        except nx.NetworkXUnbounded:
            neg = True
        if not r['rows']: return [f'no row; expected path length {exp}'] if not neg else []
        x = r['rows'][0]
        if x['negativeCycle'] != neg: m.append(f'negativeCycle {x["negativeCycle"]} expected {neg}')
        if not neg and abs(x['weight'] - exp) > 1e-9: m.append(f'weight {x["weight"]} expected {exp} path {[vi(v) for v in x["path"]]}')
        return m
    CHK['bellman'].append(bf)
    # negative cycle example
    s = new('bellman_neg')
    for i in range(1, 6): s.V('Account', id=i)
    for a, b, w in [(0,1,1),(1,2,-2),(2,1,1),(2,3,1),(3,4,1)]: s.E('TRANSFER', a, b, cost=float(w))
    s.Q('chk', "MATCH (a:Account {id:1}), (b:Account {id:5}) CALL algo.bellmanford(a, b, 'TRANSFER', 'cost') YIELD path, weight, negativeCycle RETURN path, weight, negativeCycle")
    CHK['bellman_neg'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else ([] if res[(sc.name,'chk')]['rows'] and res[(sc.name,'chk')]['rows'][0]['negativeCycle'] is True else ['negative cycle not flagged: ' + json.dumps(res[(sc.name,'chk')]['rows'])]))
    # all simple paths
    SE = [(0,1),(1,2),(2,3),(0,3),(1,3),(3,4),(2,4)]
    SN = ['AuthService','Cache','Queue','Database','Worker']
    s = mk('allsimple', 5, SE, 'CALLS', vt='Service', names=SN); s.doc('algo-all-simple-paths')
    Gs = ugraph(5, SE)
    exp_asp = {tuple(p) for p in nx.all_simple_paths(Gs, 0, 3, cutoff=4)}
    def asf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        got = {tuple(vi(v) for v in P(x['path'])) for x in r['rows']}
        m = [] if got == exp_asp else [f'paths got {sorted(got)} expected {sorted(exp_asp)}']
        if len(r['rows']) != len(got): m.append('duplicate paths')
        return m
    CHK['allsimple'].append(asf)
    # k shortest paths
    KE = [(0,1,1),(0,2,4),(1,2,2),(1,3,5),(2,3,1),(3,4,3),(2,4,6),(1,4,9)]
    s = new('kshortest')
    for i in range(1, 6): s.V('Router', id='R%d' % i)
    for a, b, w in KE: s.E('LINK', a, b, latency=float(w))
    s.Q('doc', "MATCH (s:Router {id:'R1'}), (t:Router {id:'R5'})\nCALL algo.kShortestPaths(s, t, 3, 'LINK', 'latency')\nYIELD path, weight, rank\nRETURN rank, path, weight ORDER BY rank ASC")
    Gk = nx.DiGraph()
    for a, b, w in KE: Gk.add_edge(a, b, weight=w)
    exp = []
    for p in nx.shortest_simple_paths(Gk, 0, 4, weight='weight'):
        exp.append((sum(Gk[a][b]['weight'] for a, b in zip(p, p[1:])), tuple(p)))
        if len(exp) == 3: break
    def kf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        got = [(x['weight'], tuple(vi(v) for v in P(x['path']))) for x in sorted(r['rows'], key=lambda x: x['rank'])]
        return [] if [g[0] for g in got] == [e[0] for e in exp] else [f'k shortest weights got {got} expected {exp}']
    CHK['kshortest'].append(kf)
    # apsp
    s = new('apsp')
    for i in range(6): s.V('City', name=str(i))
    AE = [(0,1,2),(1,2,3),(2,3,1),(0,3,9),(3,4,2),(4,0,1)]
    for a, b, w in AE: s.E('ROAD', a, b, weight=float(w))
    s.doc('algo-apsp')
    s.Q('chk', "CALL algo.apsp('weight', 'ROAD') YIELD source, target, distance RETURN source, target, distance")
    Ga = nx.DiGraph()
    for a, b, w in AE: Ga.add_edge(a, b, weight=w)
    Ga.add_node(5)
    d = dict(nx.all_pairs_dijkstra_path_length(Ga))
    def apf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = {(vi(x['source']), vi(x['target'])): x['distance'] for x in r['rows']}
        exp = {(a, b): dd for a, row in d.items() for b, dd in row.items() if a != b}
        m = []
        for k, v in exp.items():
            if k not in got: m.append(f'missing pair {k} expected {v}')
            elif abs(got[k] - v) > 1e-9: m.append(f'pair {k}: {got[k]} expected {v}')
        for k in got:
            if k not in exp: m.append(f'unexpected pair {k}')
        return m
    CHK['apsp'].append(apf)
    # bfs / dfs
    BE2 = [(0,1),(0,2),(1,3),(2,3),(3,4),(4,5),(6,0)]
    s = mk('bfs', 7, BE2, 'KNOWS', names=['Alice','Bob','Carol','Dave','Eve','Frank','Gina']); s.doc('algo-bfs')
    s.Q('chk_both', "MATCH (start:Person {name:'Alice'}) CALL algo.bfs(start, 'KNOWS', 'BOTH', 3) YIELD node, depth RETURN node, depth")
    s.Q('chk_out', "MATCH (start:Person {name:'Alice'}) CALL algo.bfs(start, 'KNOWS', 'OUT') YIELD node, depth RETURN node, depth")
    s.Q('chk_in', "MATCH (start:Person {name:'Alice'}) CALL algo.bfs(start, 'KNOWS', 'IN') YIELD node, depth RETURN node, depth")
    s.Q('chk_all', "MATCH (start:Person {name:'Alice'}) CALL algo.bfs(start) YIELD node, depth RETURN node, depth")
    Gu = ugraph(7, BE2); Gdi = digraph(7, BE2)
    def bff(res, sc):
        m = []
        for q, g, md in (('chk_both', Gu, 3), ('chk_out', Gdi, None), ('chk_in', Gdi.reverse(), None), ('chk_all', Gu, None)):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            dist = nx.single_source_shortest_path_length(g, 0, cutoff=md); dist.pop(0)
            m += cmp_map(r['rows'], 'node', 'depth', dist, 0, q + ': ')
        return m
    CHK['bfs'].append(bff)
    s = mk('dfs', 7, BE2, 'DEPENDS_ON', vt='Module', names=['core','util','io','net','http','tls','zzz']); s.doc('algo-dfs')
    s.Q('chk_out', "MATCH (start:Module {name:'core'}) CALL algo.dfs(start, 'DEPENDS_ON', 'OUT') YIELD node, depth RETURN node, depth")
    s.Q('chk_depth', "MATCH (start:Module {name:'core'}) CALL algo.dfs(start, 'DEPENDS_ON', 'OUT', 2) YIELD node, depth RETURN node, depth")
    def dff(res, sc):
        m = []
        r = res[(sc.name, 'chk_out')]
        if 'error' in r: return ['error ' + r['error']]
        got = {vi(x['node']) for x in r['rows']}; exp = set(nx.descendants(Gdi, 0))
        if got != exp: m.append(f'dfs reachable got {sorted(got)} expected {sorted(exp)}')
        # the depth of a DFS-discovered vertex is the length of its tree path, at least the BFS distance
        dist = nx.single_source_shortest_path_length(Gdi, 0)
        for x in r['rows']:
            if x['depth'] < dist[vi(x['node'])]: m.append(f'vertex {vi(x["node"])} depth {x["depth"]} below shortest distance {dist[vi(x["node"])]}')
        r = res[(sc.name, 'chk_depth')]
        if 'rows' in r:
            for x in r['rows']:
                if x['depth'] > 2: m.append(f'maxDepth 2 but depth {x["depth"]} returned for vertex {vi(x["node"])}')
        return m
    CHK['dfs'].append(dff)
    # Dijkstra single source
    s = new('sssp')
    for i, nm in enumerate(names): s.V('City', name=nm)
    for a, b, w in RE: s.E('ROAD', a, b, distance=float(w))
    s.doc('algo-dijkstra-single-source')
    s.Q('chk', "MATCH (hub:City {name:'London'}) CALL algo.dijkstra.singleSource(hub, 'ROAD', 'distance', 'OUT') YIELD node, cost RETURN node, cost")
    s.Q('chk_rome', "MATCH (hub:City {name:'Rome'}) CALL algo.dijkstra.singleSource(hub, 'ROAD', 'distance', 'OUT') YIELD node, cost RETURN node, cost")
    s.Q('chk_rome_both', "MATCH (hub:City {name:'Rome'}) CALL algo.dijkstra.singleSource(hub, 'ROAD', 'distance', 'BOTH') YIELD node, cost RETURN node, cost")
    def ssf(res, sc):
        m = []
        for q, src, g in (('chk', 5, G), ('chk_rome', 0, G), ('chk_rome_both', 0, U)):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            dd = nx.single_source_dijkstra_path_length(g, src, weight='weight'); dd.pop(src)
            m += cmp_map(r['rows'], 'node', 'cost', dd, 1e-9, q + ': ')
        return m
    CHK['sssp'].append(ssf)
    # longest path
    LE = [(0,1,1),(0,2,1),(1,3,1),(2,3,1),(3,4,1),(2,4,1),(5,2,1)]
    s = new('longest')
    for nm in ['a','b','c','d','e','f']: s.V('Task', name=nm)
    for a, b, w in LE: s.E('DEPENDS_ON', a, b, weight=float(w))
    s.doc('algo-longest-path-dag')
    s.Q('chk', "CALL algo.longestPath('DEPENDS_ON') YIELD node, distance, source RETURN node, distance, source")
    s.Q('chk_w', "CALL algo.longestPath('DEPENDS_ON', 'weight') YIELD node, distance, source RETURN node, distance, source")
    Gl = nx.DiGraph()
    for a, b, w in LE: Gl.add_edge(a, b, weight=w)
    def lf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        # longest distance reaching each vertex from any source
        dist = {}
        for v in nx.topological_sort(Gl):
            dist[v] = max([dist[p] + 1 for p in Gl.predecessors(v)], default=0)
        return cmp_map(r['rows'], 'node', 'distance', dist, 1e-9, 'longestPath: ')
    CHK['longest'].append(lf)
    # msa
    ME = [(0,1,1),(0,2,5),(1,2,2),(2,3,1),(1,3,6),(3,1,1),(3,4,2),(4,2,1)]
    s = new('msa')
    for nm in ['Rome','Milan','Naples','Turin','Genoa']: s.V('City', name=nm)
    for a, b, w in ME: s.E('ROAD', a, b, distance=float(w))
    s.doc('algo-msa', "MATCH (r:City {name:'Rome'})\nCALL algo.msa(r, 'ROAD', 'distance')\nYIELD source, target, weight, totalWeight\nRETURN source, target, weight, totalWeight ORDER BY weight")
    Gm = nx.DiGraph()
    for a, b, w in ME: Gm.add_edge(a, b, weight=w)
    # chu-liu/edmonds via networkx on graph with root; minimum_spanning_arborescence needs root-less: add virtual root
    Gm2 = Gm.copy()
    for v in range(5): Gm2.add_edge('r', v, weight=1000 if v != 0 else 0)
    arb = nx.minimum_spanning_arborescence(Gm2)
    tw = sum(d['weight'] for a, b, d in arb.edges(data=True) if a != 'r' or b == 0 and False)
    tw = sum(Gm[a][b]['weight'] for a, b in arb.edges() if a != 'r')
    def mf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        tot = sum(x['weight'] for x in r['rows']); m = []
        if abs(tot - tw) > 1e-9: m.append(f'msa weight {tot} expected {tw}')
        if len(r['rows']) != 4: m.append(f'{len(r["rows"])} edges expected 4')
        if r['rows'] and abs(r['rows'][0]['totalWeight'] - tot) > 1e-9: m.append(f'totalWeight {r["rows"][0]["totalWeight"]} != sum {tot}')
        return m
    CHK['msa'].append(mf)
    # steiner
    TE = [(0,1,2),(1,2,2),(2,3,2),(0,4,3),(4,3,3),(1,5,1),(5,2,1),(5,6,1)]
    s = new('steiner')
    for nm in ['Rome','Milan','Naples','Turin','Genoa','Pisa','Siena']: s.V('City', name=nm)
    for a, b, w in TE: s.E('ROAD', a, b, distance=float(w))
    s.Q('doc', "MATCH (a:City {name:'Rome'}), (b:City {name:'Milan'}), (c:City {name:'Naples'})\nCALL algo.steinerTree([a, b, c], 'ROAD', 'distance')\nYIELD source, target, weight, totalWeight\nRETURN source.name, target.name, weight")
    s.Q('chk', "MATCH (a:City {name:'Rome'}), (b:City {name:'Milan'}), (c:City {name:'Naples'}) CALL algo.steinerTree([a, b, c], 'ROAD', 'distance') YIELD source, target, weight, totalWeight RETURN source, target, weight, totalWeight")
    Gt = nx.Graph()
    for a, b, w in TE: Gt.add_edge(a, b, weight=w)
    def stf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        T = nx.Graph()
        for x in r['rows']: T.add_edge(vi(x['source']), vi(x['target']))
        m = []
        if not all(t in T for t in (0, 1, 2)): m.append('a terminal is missing from the tree')
        elif not nx.is_connected(T): m.append('result is not connected')
        tot = sum(x['weight'] for x in r['rows'])
        opt = nx.approximation.steiner_tree(Gt, [0, 1, 2], weight='weight'); ow = sum(d['weight'] for _, _, d in opt.edges(data=True))
        if tot > 2 * ow + 1e-9: m.append(f'weight {tot} above 2 x reference {ow}')
        if r['rows'] and abs(r['rows'][0]['totalWeight'] - tot) > 1e-9: m.append(f'totalWeight {r["rows"][0]["totalWeight"]} != edge sum {tot}')
        m.append(f'info steiner edges {[(vi(x["source"]), vi(x["target"]), x["weight"]) for x in r["rows"]]} total {tot} reference {ow}')
        return m
    CHK['steiner'].append(stf)
c_paths()

# ------------------------------------------------------------------ similarity and link prediction
def c_sim():
    E = [(0,1),(0,2),(0,3),(1,2),(1,4),(2,4),(3,5),(4,5),(5,6),(6,7),(3,7)]
    G = ugraph(8, E)
    NM = ['Alice','Bob','Charlie','Dave','Eve','Frank','Gina','Hal']
    s = mk('jaccard', 8, E, 'LIKES', vt='User', names=NM); s.doc('algo-jaccard')
    s.Q('chk', "MATCH (u:User {name:'Alice'}) CALL algo.jaccard(u, 'LIKES', 'BOTH', 0.0) YIELD node1, node2, similarity RETURN node2, similarity")
    s.Q('chk_cut', "MATCH (u:User {name:'Alice'}) CALL algo.jaccard(u, 'LIKES', 'BOTH', 0.2) YIELD node1, node2, similarity RETURN node2, similarity")
    N = lambda v: set(G[v])
    exp = {v: len(N(0) & N(v)) / len(N(0) | N(v)) for v in range(1, 8) if N(0) | N(v)}
    def jf(res, sc):
        m = []
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = {vi(x['node2']): x['similarity'] for x in r['rows']}
        for v, e in exp.items():
            if e > 0 and v not in got: m.append(f'jaccard missing vertex {v} expected {e}')
            elif v in got and abs(got[v] - e) > 1e-9: m.append(f'jaccard vertex {v}: {got[v]} expected {e}')
        r = res[(sc.name, 'chk_cut')]
        if 'rows' in r:
            g2 = {vi(x['node2']): x['similarity'] for x in r['rows']}
            e2 = {v: e for v, e in exp.items() if e >= 0.2}
            if set(g2) != set(e2): m.append(f'cutoff 0.2: got {sorted(g2)} expected {sorted(e2)}')
        return m
    CHK['jaccard'].append(jf)
    s = mk('adamic', 8, E, 'KNOWS', names=NM); s.doc('algo-adamic-adar', "MATCH (p:Person {name:'Bob'})\nCALL algo.adamicAdar(p, 'KNOWS', 'BOTH', 0.5)\nYIELD node1, node2, score\nRETURN node2, score ORDER BY score DESC LIMIT 10")
    s.Q('chk', "MATCH (p:Person {name:'Bob'}) CALL algo.adamicAdar(p, 'KNOWS', 'BOTH', 0.0) YIELD node1, node2, score RETURN node2, score")
    pairs_aa = {(1, v): s_ for u, v, s_ in nx.adamic_adar_index(G, [(1, v) for v in range(8) if v != 1 and not G.has_edge(1, v)])}
    def aaf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = {vi(x['node2']): x['score'] for x in r['rows']}; m = []
        for (a, b), e in pairs_aa.items():
            if e > 0 and b not in got: m.append(f'adamicAdar missing {b} expected {e}')
            elif b in got and abs(got[b] - e) > 1e-9: m.append(f'adamicAdar {b}: {got[b]} expected {e}')
        for b in got:
            if G.has_edge(1, b): m.append(f'adjacent vertex {b} returned although docs say non-adjacent only')
        return m
    CHK['adamic'].append(aaf)
    s = mk('common', 8, E, 'FOLLOWS', vt='User', names=NM); s.doc('algo-common-neighbors')
    s.Q('chk', "MATCH (u:User {name:'Charlie'}) CALL algo.commonNeighbors(u, 'FOLLOWS', 'BOTH', 1) YIELD node1, node2, commonNeighbors RETURN node2, commonNeighbors")
    def cnf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = {vi(x['node2']): x['commonNeighbors'] for x in r['rows']}
        exp = {v: len(set(G[2]) & set(G[v])) for v in range(8) if v != 2}
        exp = {v: c for v, c in exp.items() if c >= 1}
        return [] if got == exp else [f'commonNeighbors got {got} expected {exp}']
    CHK['common'].append(cnf)
    s = mk('prefatt', 8, E, 'KNOWS', vt='User'); s.doc('algo-preferential-attachment', "MATCH (u:User {id:1})\nCALL algo.preferentialAttachment(u, 'KNOWS', 'BOTH')\nYIELD node1, node2, score\nRETURN node2, score ORDER BY score DESC LIMIT 10")
    s.Q('chk', "MATCH (u:User {id:1}) CALL algo.preferentialAttachment(u, 'KNOWS', 'BOTH') YIELD node1, node2, score RETURN node2, score")
    def paf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = {vi(x['node2']): x['score'] for x in r['rows']}
        exp = {v: G.degree(1) * G.degree(v) for v in range(8) if v != 1}
        m = [f'preferentialAttachment {v}: got {got.get(v)} expected {e}' for v, e in exp.items() if got.get(v) != e]
        return m
    CHK['prefatt'].append(paf)
    s = mk('resalloc', 8, E, 'INTERACTS', vt='Protein', names=NM)
    for i, v in enumerate(s.v): v['p']['id'] = 'P%d' % (i + 1)
    s.Q('doc', DOC['algo-resource-allocation'])
    s.Q('chk', "MATCH (p:Protein {id:'P1'}) CALL algo.resourceAllocation(p, 'INTERACTS', 'BOTH', 0.0) YIELD node1, node2, score RETURN node2, score")
    ra = {b: s_ for a, b, s_ in nx.resource_allocation_index(G, [(0, v) for v in range(1, 8) if not G.has_edge(0, v)])}
    def raf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        got = {vi(x['node2']): x['score'] for x in r['rows']}; m = []
        for b, e in ra.items():
            if e > 0 and b not in got: m.append(f'resourceAllocation missing {b} expected {e}')
            elif b in got and abs(got[b] - e) > 1e-9: m.append(f'resourceAllocation {b}: {got[b]} expected {e}')
        return m
    CHK['resalloc'].append(raf)
    # simrank
    SE = [(0,2),(1,2),(0,3),(1,3),(2,4),(3,4),(5,0)]
    s = new('simrank')
    for i in range(1, 7): s.V('Paper', id='P%d' % i)
    for a, b in SE: s.E('CITES', a, b)
    s.doc('algo-sim-rank')
    s.Q('chk', "MATCH (a:Paper {id:'P1'}), (b:Paper {id:'P2'}) CALL algo.simRank(a, b, 'CITES', 0.8, 10) YIELD similarity, nodeAId, nodeBId RETURN nodeAId, nodeBId, similarity")
    s.Q('chk24', "MATCH (a:Paper {id:'P3'}), (b:Paper {id:'P4'}) CALL algo.simRank(a, b, 'CITES', 0.8, 10) YIELD similarity, nodeAId, nodeBId RETURN nodeAId, nodeBId, similarity")
    Gs = digraph(6, SE)
    sr = nx.simrank_similarity(Gs, importance_factor=0.8, max_iterations=10, tolerance=1e-12)
    def srf(res, sc):
        m = []
        for q, (a, b) in (('chk', (0, 1)), ('chk24', (2, 3))):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            if abs(r['rows'][0]['similarity'] - sr[a][b]) > 1e-6: m.append(f'simRank({a},{b}) {r["rows"][0]["similarity"]} expected {sr[a][b]} (networkx, 10 iterations)')
        return m
    CHK['simrank'].append(srf)
    # knn
    s = mk('knn', 8, E, 'KNOWS', names=NM); s.doc('algo-knn')
    s.Q('chk', "CALL algo.knn(2, 'KNOWS', 'BOTH') YIELD node1, node2, similarity RETURN node1, node2, similarity")
    def knf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        m = []
        per = {}
        for x in r['rows']: per.setdefault(vi(x['node1']), []).append((vi(x['node2']), x['similarity']))
        for u in range(8):
            sims = sorted(((len(set(G[u]) & set(G[v])) / len(set(G[u]) | set(G[v])) if (set(G[u]) | set(G[v])) else 0.0) for v in range(8) if v != u), reverse=True)
            got = sorted((s_ for _, s_ in per.get(u, [])), reverse=True)
            if len(per.get(u, [])) > 2: m.append(f'vertex {u}: {len(per[u])} neighbours returned for k=2')
            if got != sims[:len(got)] and len(got) <= 2:
                m.append(f'vertex {u}: similarities {got} but the top ones are {sims[:2]}')
        return m
    CHK['knn'].append(knf)
    comm = [0,0,0,1,1,1,2,2]
    s = mk('samecomm', 8, E, 'KNOWS', names=NM, vprops=lambda i: {'community': comm[i]}); s.doc('algo-same-community')
    def scf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        got = {(x['a.name'], x['b.name']) for x in r['rows']}
        exp = {(NM[a], NM[b]) for a in range(8) for b in range(8) if a != b and comm[a] == comm[b]}
        return [] if got == exp else [f'sameCommunity pairs got {len(got)} expected {len(exp)}']
    CHK['samecomm'].append(scf)
    s = mk('totalnb', 8, E, 'KNOWS', names=NM); s.doc('algo-total-neighbors')
    def tnf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        e = len(set(G[0]) | set(G[1]))
        got = r['rows'][0]['totalNeighbours'] if r['rows'] else None
        return [] if got == e else [f'totalNeighbors got {got} expected {e}']
    CHK['totalnb'].append(tnf)
c_sim()

# ------------------------------------------------------------------ flow, walk, science, embeddings
def c_misc():
    FE = [(0,1,16),(0,2,13),(1,2,10),(2,1,4),(1,3,12),(3,2,9),(2,4,14),(4,3,7),(3,5,20),(4,5,4)]
    s = new('maxflow')
    ids = ['source','a','b','c','d','sink']
    for i in ids: s.V('Node', id=i)
    for a, b, w in FE: s.E('PIPE', a, b, capacity=float(w))
    s.doc('algo-max-flow')
    Gf = nx.DiGraph()
    for a, b, w in FE: Gf.add_edge(a, b, capacity=w)
    ev = nx.maximum_flow_value(Gf, 0, 5)
    CHK['maxflow'].append(lambda res, sc: ['error ' + res[(sc.name,'doc')]['error']] if 'error' in res[(sc.name,'doc')] else ([] if res[(sc.name,'doc')]['rows'] and abs(res[(sc.name,'doc')]['rows'][0]['maxFlow'] - ev) < 1e-9 else [f'maxFlow got {res[(sc.name,"doc")]["rows"]} expected {ev}']))
    # parallel edges + antiparallel
    s = new('maxflow_par')
    for i in ids: s.V('Node', id=i)
    PE = [(0,1,3),(0,1,4),(1,5,5),(0,5,1),(5,0,2)]
    for a, b, w in PE: s.E('PIPE', a, b, capacity=float(w))
    s.Q('chk', "MATCH (src:Node {id:'source'}), (sink:Node {id:'sink'}) CALL algo.maxFlow(src, sink, 'PIPE', 'capacity') YIELD maxFlow, sourceId, sinkId RETURN maxFlow, sourceId, sinkId")
    Gp = nx.DiGraph()
    for a, b, w in PE:
        if Gp.has_edge(a, b): Gp[a][b]['capacity'] += w
        else: Gp.add_edge(a, b, capacity=w)
    ev2 = nx.maximum_flow_value(Gp, 0, 5)
    CHK['maxflow_par'].append(lambda res, sc: ['error ' + res[(sc.name,'chk')]['error']] if 'error' in res[(sc.name,'chk')] else ([] if res[(sc.name,'chk')]['rows'] and abs(res[(sc.name,'chk')]['rows'][0]['maxFlow'] - ev2) < 1e-9 else [f'maxFlow with parallel edges got {res[(sc.name,"chk")]["rows"]} expected {ev2}']))
    # random walk
    WE = [(0,1),(1,2),(2,3),(3,0),(2,4)]
    s = new('randomwalk')
    for i, nm in enumerate(['home','a','b','c','d']): s.V('Page', id=nm)
    for a, b in WE: s.E('LINKS_TO', a, b)
    s.doc('algo-random-walk')
    def rwf(res, sc):
        r = res[(sc.name, 'doc')]
        if 'error' in r: return ['error ' + r['error']]
        x = r['rows'][0]; p = [vi(v) for v in P(x['path'])]; m = []
        for a, b in zip(p, p[1:]):
            if (a, b) not in WE: m.append(f'walk step {a}->{b} is not an OUT edge')
        if x['steps'] != len(p) - 1 and x['steps'] != len(p): m.append(f'steps {x["steps"]} with path length {len(p)}')
        return m
    CHK['randomwalk'].append(rwf)
    # assortativity, rich club
    AE = [(0,1),(0,2),(0,3),(1,2),(3,4),(4,5),(5,6),(6,7),(5,7),(2,5)]
    s = mk('assort', 8, AE, 'KNOWS'); s.doc('algo-assortativity')
    Ga = ugraph(8, AE); ea = nx.degree_assortativity_coefficient(Ga)
    CHK['assort'].append(lambda res, sc: ['error ' + res[(sc.name,'doc')]['error']] if 'error' in res[(sc.name,'doc')] else ([] if abs(res[(sc.name,'doc')]['rows'][0]['assortativity'] - ea) < 1e-9 else [f'assortativity got {res[(sc.name,"doc")]["rows"][0]["assortativity"]} networkx {ea}']))
    s = mk('richclub', 8, AE, 'KNOWS'); s.doc('algo-rich-club')
    s.Q('chk', "CALL algo.richClub('KNOWS', 1) YIELD degree, richClubCoefficient, nodeCount, edgeCount RETURN degree, richClubCoefficient, nodeCount, edgeCount")
    rc = nx.rich_club_coefficient(Ga, normalized=False)
    def rcf(res, sc):
        r = res[(sc.name, 'chk')]
        if 'error' in r: return ['error ' + r['error']]
        m = []
        for x in r['rows']:
            k = x['degree']
            if k in rc and abs(x['richClubCoefficient'] - rc[k]) > 1e-9: m.append(f'richClub k={k}: {x["richClubCoefficient"]} networkx {rc[k]}')
            nodes = [v for v in Ga if Ga.degree(v) > k]
            if x['nodeCount'] != len(nodes): m.append(f'richClub k={k}: nodeCount {x["nodeCount"]} expected {len(nodes)}')
            if x['edgeCount'] != Ga.subgraph(nodes).number_of_edges(): m.append(f'richClub k={k}: edgeCount {x["edgeCount"]} expected {Ga.subgraph(nodes).number_of_edges()}')
        return m
    CHK['richclub'].append(rcf)
    s = mk('influence', 8, AE, 'FOLLOWS'); s.doc('algo-influence-maximization')
    # embeddings
    for nm, doc, dim in (('fastrp', 'algo-fastrp', 64), ('node2vec', 'algo-node2vec', 64), ('graphsage', 'algo-graphsage', 32), ('hashgnn', 'algo-hashgnn', 64)):
        s = mk(nm, 8, AE, 'KNOWS', names=['n%d' % i for i in range(8)]); s.doc(doc)
        def ef(res, sc, dim=dim):
            r = res[(sc.name, 'doc')]
            if 'error' in r: return ['error ' + r['error']]
            m = []
            if len(r['rows']) != 8: m.append(f'{len(r["rows"])} rows for 8 vertices')
            for x in r['rows']:
                if len(x['embedding']) != dim: m.append(f'embedding length {len(x["embedding"])} expected {dim}')
                if any(isinstance(v, str) for v in x['embedding']): m.append('non finite embedding value'); break
            return m
        CHK[nm].append(ef)
    # sql functions
    s = new('sqlpaths')
    for i in range(6): s.V('Person', name=str(i))
    for a, b, w in [(0,1,1),(1,2,2),(2,5,1),(0,3,5),(3,5,1),(1,4,1),(4,5,7)]: s.E('KNOWS', a, b, weight=float(w), cost=float(w))
    s.Q('dij', "SELECT dijkstra((SELECT FROM Person WHERE name='0'), (SELECT FROM Person WHERE name='5'), 'weight', 'OUT') AS path", 'sql')
    s.Q('dij_map', "SELECT dijkstra((SELECT FROM Person WHERE name='0'), (SELECT FROM Person WHERE name='5'), 'weight', { direction: 'OUT', maxDepth: 20 }) AS path", 'sql')
    s.Q('bf', "SELECT bellmanFord((SELECT FROM Person WHERE name='0'), (SELECT FROM Person WHERE name='5'), 'cost') AS path", 'sql')
    s.Q('bf_map', "SELECT bellmanFord((SELECT FROM Person WHERE name='0'), (SELECT FROM Person WHERE name='5'), 'cost', { direction: 'OUT' }) AS path", 'sql')
    s.Q('sp', "SELECT shortestPath((SELECT FROM Person WHERE name='0'), (SELECT FROM Person WHERE name='5'), 'BOTH', 'KNOWS') AS path", 'sql')
    s.Q('sp_map', "SELECT shortestPath((SELECT FROM Person WHERE name='0'), (SELECT FROM Person WHERE name='5'), { direction: 'BOTH', edgeTypeNames: ['KNOWS'], maxDepth: 6 }) AS path", 'sql')
    s.Q('sp_default', "SELECT shortestPath((SELECT FROM Person WHERE name='0'), (SELECT FROM Person WHERE name='5')) AS path", 'sql')
    def sqf(res, sc):
        m = []
        for q, want in (('dij', [0, 1, 2, 5]), ('dij_map', [0, 1, 2, 5]), ('bf', [0, 1, 2, 5]), ('bf_map', [0, 1, 2, 5])):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            p = [vi(v) for v in P(r['rows'][0]['path'])]
            if p != want: m.append(f'{q}: path {p} expected {want}')
        for q in ('sp', 'sp_map', 'sp_default'):
            r = res[(sc.name, q)]
            if 'error' in r: m.append(q + ' error ' + r['error']); continue
            p = [vi(v) for v in P(r['rows'][0]['path'])]
            if len(p) != 4 and len(p) != 3: m.append(f'{q}: path {p} (shortest by hops has 3 vertices: 0,3,5)')
        return m
    CHK['sqlpaths'].append(sqf)
c_misc()

# ------------------------------------------------------------------ driver
def build(path):
    json.dump([s.spec() for s in SC], open(path, 'w'))
    print(len(SC), 'scenarios,', sum(len(s.q) for s in SC), 'queries')

def check(specpath, respath):
    res = {}
    for line in open(respath):
        line = line.strip()
        if not line.startswith('{'): continue
        d = json.loads(line); res[(d['scenario'], d['id'])] = d
    bad = 0; docerr = 0
    for sc in SC:
        # documented example
        r = res.get((sc.name, 'doc'))
        lines = []
        if r is None and any(q['id'] == 'doc' for q in sc.q): lines.append('  doc: NO RESULT')
        elif r is not None and 'error' in r: lines.append('  DOC EXAMPLE ERROR: ' + r['error']); docerr += 1
        for f in CHK[sc.name]:
            try: msgs = f(res, sc)
            except Exception as e: msgs = [f'checker exception {type(e).__name__}: {e}']
            lines += ['  ' + m for m in msgs]
        if lines:
            print('###', sc.name); print('\n'.join(lines)); bad += 1
        else: print('ok ', sc.name)
    print('scenarios with output:', bad, 'doc errors:', docerr)

if __name__ == '__main__':
    if sys.argv[1] == 'build': build(sys.argv[2])
    else: check(sys.argv[2], sys.argv[3])

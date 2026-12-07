#!/usr/bin/env python3 -I
"""vec_check.py: vectorNeighbors on both servers against brute force (db 'vec' built by `srvdiff.py run vec`). Same 12 query vectors per similarity as the vec set.
Prints one JSON line: per similarity, recall@5 of each server against the exact top 5, the native/JVM overlap, and whether the scores are equal."""
import json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import srvdiff
rnd = random.Random(7); dim = 16
vecs = [[round(rnd.gauss(0, 1), 4) for _ in range(dim)] for _ in range(600)]
def dist(sim, a, b):
    if sim == 'COSINE': return 1 - sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))
    if sim == 'EUCLIDEAN': return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))
    return -sum(x * y for x, y in zip(a, b))
res = {}
srv = {n: srvdiff.Srv(n) for n in ('native', 'jvm')}
for sim in ('COSINE', 'EUCLIDEAN', 'DOT_PRODUCT'):
    for n, s in srv.items():
        s.req('POST', '/api/v1/command/vec', {'language': 'sql', 'command': 'DROP INDEX `VV[emb]`'})
        st, js = s.req('POST', '/api/v1/command/vec', {'language': 'sql', 'command': 'CREATE INDEX ON VV (emb) LSM_VECTOR METADATA {"dimensions": 16, "similarity": "%s"}' % sim})
        if st != 200: res[sim + '-' + n + '-create'] = [st, js.get('detail')]
    rec = {'native': [], 'jvm': []}; ov = []; same_scores = 0; exact = 0; first = None
    for k in range(12):
        qv = [round(rnd.gauss(0, 1), 4) for _ in range(dim)]
        truth = sorted(range(600), key=lambda i: dist(sim, qv, vecs[i]))[:5]
        got = {}
        for n, s in srv.items():
            st, js = s.req('POST', '/api/v1/query/vec', {'language': 'sql', 'command': "SELECT vectorNeighbors('VV[emb]', %s, 5) AS r" % json.dumps(qv)})
            items = js['result'][0]['r'] if st == 200 else []
            got[n] = [(it['record']['id'], [v for kk, v in it.items() if kk != 'record' and isinstance(v, (int, float))]) for it in items]
            if first is None and items: first = items[0]
            rec[n].append(len({i for i, _ in got[n]} & set(truth)) / 5)
        ov.append(len({i for i, _ in got['native']} & {i for i, _ in got['jvm']}) / 5)
        exact += got['native'] == got['jvm']
    res[sim] = {'recall_native': round(sum(rec['native']) / 12, 3), 'recall_jvm': round(sum(rec['jvm']) / 12, 3), 'overlap_native_jvm': round(sum(ov) / 12, 3), 'identical_answers_of_12': exact}
res['item_keys'] = sorted(first.keys()) if first else None
print(json.dumps(res))

# REMOVE WHEN: see ingest.py. compare_ingest.py OUT.json: every path against doc_set (Document.set per value, the exact entry point), per
# record and property: the stored Java class and value. A property stored as null on one side and absent on the other is counted apart.
import json, sys, collections
d = json.load(open(sys.argv[1])); D = d['dump']; ref = D['doc_set']
print('engine', d['engine'], 'declared' if d['declared'] else 'schemaless', 'rows', d['rows'], 'errors', d['err'])
for p, recs in D.items():
    if p == 'doc_set': continue
    kinds = collections.Counter(); ex = {}
    for rid, rp in ref.items():
        if p == 'cypher_unwind_params' and 'mp' in rp: continue
        q = recs.get(rid)
        if q is None: kinds['record missing'] += 1; continue
        for k in sorted(set(rp) | set(q)):
            a, b = rp.get(k, 'ABSENT'), q.get(k, 'ABSENT')
            if a == b: continue
            if {json.dumps(a), json.dumps(b)} <= {'null', '"ABSENT"'}: kind = f'{k}: null vs absent ({json.dumps(a)} -> {json.dumps(b)})'
            else: kind = f'{k}: {json.dumps(a)[:120]} -> {json.dumps(b)[:120]}'
            kinds[kind] += 1
    print(f'\n{p}: {"same as doc_set" if not kinds else sum(kinds.values())} ' + ('' if not kinds else 'differences'))
    for k, n in kinds.most_common(30): print(f'  x{n} {k}')

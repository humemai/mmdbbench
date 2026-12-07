# REMOVE WHEN: see run-reimp.sh. compare_reimp.py [OUTDIR]: compare_idx.py with RIDs replaced by the record's key on each side (an import
# renumbers RIDs): a vertex is Type:id, an edge Type:outkey->inkey:props#k (ridmap-*.tsv from Arc.java's ridmap mode).
import json, sys, re, collections
O = sys.argv[1] if len(sys.argv) > 1 else 'out-reimp-58e00054b1'
M = {side: dict(l.rstrip('\n').split('\t', 1) for l in open(f'{O}/ridmap-{side}.tsv')) for side in ('plain', 'reimp')}
RID = re.compile(r'^#\d+:\d+$')
def norm(v, m):
    if isinstance(v, str) and RID.match(v): return m.get(v, 'UNMAPPED ' + v)
    if isinstance(v, float): return float(f'{v:.9g}')
    if isinstance(v, list): return sorted((norm(x, m) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, dict): return {k: norm(x, m) for k, x in v.items()}
    return v
def canon(rows, m): return [json.dumps(norm(r, m), sort_keys=True) for r in rows or []]
def ecls(r): return 'ok' if r.get('ok') else re.sub(r'[:(].*', '', str(r.get('err')))[:50]
tot = collections.Counter(); ex = collections.defaultdict(list)
for s, qf in [('main', 'queries'), ('sem', 'queries_sem'), ('r2', 'queries_r2'), ('y', 'queries_y')]:
    try: I = {r['id']: r for r in map(json.loads, open(f'{O}/{s}.arc.jsonl'))}
    except FileNotFoundError: continue
    P = {r['id']: r for r in map(json.loads, open(f'out-58e00054b1/{s}.arc.jsonl'))}
    Q = {r['id']: r['q'] for r in map(json.loads, open(f'out-58e00054b1/{qf}.jsonl'))}
    for k, i in I.items():
        p = P.get(k)
        if p is None: kind = 'missing-plain'
        elif ecls(p) != ecls(i): kind = f'outcome {ecls(p)} -> {ecls(i)}'
        elif not p.get('ok'): kind = 'same'
        else:
            a, b = canon(p.get('rows'), M['plain']), canon(i.get('rows'), M['reimp'])
            if sorted(a) != sorted(b): kind = 'rows'
            elif a != b and re.search(r'\bORDER BY\b', Q[k], re.I): kind = 'order'
            else: kind = 'same'
        tot[(s, kind)] += 1
        if kind != 'same' and len(ex[kind]) < 4: ex[kind].append((s, k, Q[k], p, i))
for (s, kind), n in sorted(tot.items()): print(f'{s:5} {n:6d}  {kind}')
for kind, xs in ex.items():
    for s, k, q, p, i in xs:
        a, b = canon(p.get('rows'), M['plain']), canon(i.get('rows'), M['reimp'])
        print(f'\n## {kind} :: {s} {k}\nq: {q}\nonly plain: {sorted(set(a) - set(b))[:3]}\nonly reimp: {sorted(set(b) - set(a))[:3]}')

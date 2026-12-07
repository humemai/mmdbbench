# REMOVE WHEN: see run-idx.sh. compare_idx.py [OUTDIR]: per query set, the indexed arm against the plain arm (same build): outcome, rows as a
# multiset (as a sequence when the query orders), with timings dropped. Prints counts per kind and up to 4 examples per kind.
import json, sys, re, collections
O = sys.argv[1] if len(sys.argv) > 1 else 'out-idx-58e00054b1'
def norm(v):  # an index changes scan order: collect() order and float summation order are not answers, so lists are sorted and floats rounded
    if isinstance(v, float): return float(f'{v:.9g}')
    if isinstance(v, list): return sorted((norm(x) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, dict): return {k: norm(x) for k, x in v.items()}
    return v
def canon(rows): return [json.dumps(norm(r), sort_keys=True) for r in rows or []]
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
            a, b = canon(p.get('rows')), canon(i.get('rows'))
            if sorted(a) != sorted(b): kind = 'rows'
            elif a != b and re.search(r'\bORDER BY\b', Q[k], re.I): kind = 'order'
            else: kind = 'same'
        tot[(s, kind)] += 1
        if kind != 'same' and len(ex[kind]) < 4: ex[kind].append((s, k, Q[k], p, i))
for (s, kind), n in sorted(tot.items()): print(f'{s:5} {n:6d}  {kind}')
for kind, l in ex.items():
    for s, k, q, p, i in l:
        print(f'\n## {kind} :: {s} {k}\nq: {q}\nplain: {ecls(p)} {canon(p.get("rows"))[:5]} ({len(p.get("rows") or [])} rows) {str(p.get("err"))[:150] if not p.get("ok") else ""}\nidx:   {ecls(i)} {canon(i.get("rows"))[:5]} ({len(i.get("rows") or [])} rows) {str(i.get("err"))[:150] if not i.get("ok") else ""}')

# REMOVE WHEN: see run-access.sh. compare_access.py [OUTDIR]: (1) HTTP against embedded (same database copy, so the same RIDs), as
# compare_idx.py; the server cuts at 20,000 rows where the embedded run says TOOBIG, which counts as the same. (2) Bolt against embedded
# through compare.py (Bolt as both oracles, so CANDIDATE = embedded differs from Bolt), in OUTDIR/cmp/<set>.class.jsonl.
import json, sys, re, collections, os, subprocess
O = sys.argv[1] if len(sys.argv) > 1 else 'out-access-58e00054b1'
def norm(v):  # a record is its RID: over HTTP a returned vertex comes back as its properties, embedded as its RID under the alias
    if isinstance(v, dict) and '@rid' in v: return v['@rid']
    if v in ('NaN', 'Infinity', '-Infinity'): return None   # JSON has no NaN: Result.toJSON() writes null, the HTTP serializer the string
    if isinstance(v, float): return float(f'{v:.9g}')
    if isinstance(v, list): return sorted((norm(x) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, dict): return {k: norm(x) for k, x in v.items()}
    return v
def canon(rows): return [json.dumps(norm(r), sort_keys=True) for r in rows or []]
def ecls(r): return 'ok' if r.get('ok') else re.sub(r'^[\w.]*\.', '', re.sub(r'[:(].*', '', str(r.get('err'))))[:50]   # HTTP names the class with its package
tot = collections.Counter(); ex = collections.defaultdict(list)
SETS = [('main', 'queries'), ('sem', 'queries_sem'), ('r2', 'queries_r2'), ('y', 'queries_y')]
for s, qf in SETS:
    try: H = {r['id']: r for r in map(json.loads, open(f'{O}/{s}.http.jsonl'))}
    except FileNotFoundError: continue
    P = {r['id']: r for r in map(json.loads, open(f'out-58e00054b1/{s}.arc.jsonl'))}
    Q = {r['id']: r['q'] for r in map(json.loads, open(f'out-58e00054b1/{qf}.jsonl'))}
    for k, h in H.items():
        p = P.get(k)
        if p is None: kind = 'missing-plain'
        elif ecls(p) == 'TOOBIG' and h.get('ok') and len(h.get('rows') or []) == 20000: kind = 'same'
        elif ecls(p) != ecls(h): kind = f'outcome {ecls(p)} -> {ecls(h)}'
        elif not p.get('ok'): kind = 'same'
        else:
            a, b = canon(p.get('rows')), canon(h.get('rows'))
            if sorted(a) != sorted(b): kind = 'rows'
            elif a != b and re.search(r'\bORDER BY\b', Q[k], re.I): kind = 'order'
            else: kind = 'same'
        tot[(s, kind)] += 1
        if kind != 'same' and len(ex[kind]) < 4: ex[kind].append((s, k, Q[k], p, h))
print('HTTP against embedded')
for (s, kind), n in sorted(tot.items()): print(f'  {s:5} {n:6d}  {kind}')
for kind, xs in ex.items():
    for s, k, q, p, h in xs:
        a, b = canon(p.get('rows')), canon(h.get('rows'))
        print(f'\n## {kind} :: {s} {k}\nq: {q}\nembedded: {p.get("err") or sorted(set(a) - set(b))[:3]}\nhttp:     {h.get("err") or sorted(set(b) - set(a))[:3]}')
print('\nBolt against embedded (compare.py)')
os.makedirs(f'{O}/cmp', exist_ok=True)
for s, qf in SETS:
    if not os.path.exists(f'{O}/{s}.bolt.jsonl'): continue
    # Bolt carries NaN, Result.toJSON() writes null: the Bolt copy gets null for NaN and Infinity
    nf = lambda v: None if isinstance(v, float) and v != v or v in (float('inf'), float('-inf')) else [nf(x) for x in v] if isinstance(v, list) else {k: nf(x) for k, x in v.items()} if isinstance(v, dict) else v
    bolt = [json.dumps(nf(json.loads(l))) for l in open(f'{O}/{s}.bolt.jsonl') if l.strip()]
    d = f'{O}/cmp/{s}.arc.jsonl'
    if os.path.lexists(d): os.remove(d)
    os.symlink(os.path.abspath(f'out-58e00054b1/{s}.arc.jsonl'), d)
    for e in ('neo', 'lad'):
        d = f'{O}/cmp/{s}.{e}.jsonl'
        if os.path.lexists(d): os.remove(d)
        open(d, 'w').write('\n'.join(bolt) + '\n')
    r = subprocess.run([sys.executable, 'compare.py', f'out-58e00054b1/{qf}.jsonl', f'{O}/cmp/{s}'], capture_output=True, text=True)
    print(f'  {s:5}', r.stdout.strip() or r.stderr.strip()[-300:])
    # both sides failed: the embedded exception class against the Bolt status code, so an error is matched by kind, not only by failing
    pairs = collections.Counter()
    for c in map(json.loads, open(f'{O}/cmp/{s}.class.jsonl')):
        if c['class'] == 'ALLERR':
            a, b = c['det']['arc'], c['det']['neo']
            pairs[(re.sub(r'[:(].*', '', a)[:40], (re.search(r'neo4j_code: ([\w.]+)', b) or re.search(r'^(\w+)', b))[1])] += 1
    for (a, b), n in pairs.most_common(): print(f'        both fail x{n}: {a} | {b}')

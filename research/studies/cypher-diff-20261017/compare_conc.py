# REMOVE WHEN: see run-conc.sh. compare_conc.py: each thread's answers against its database's single-threaded run (rows as a
# multiset, collect() order and float summation order normalized as compare_idx.py does); timeouts counted apart.
import json, glob, collections, re
def norm(v):
    if isinstance(v, float): return float(f'{v:.9g}')
    if isinstance(v, list): return sorted((norm(x) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(v, dict): return {k: norm(x) for k, x in v.items()}
    return v
def canon(rows): return sorted(json.dumps(norm(r), sort_keys=True) for r in rows or [])
def ecls(r): return 'ok' if r.get('ok') else re.sub(r'[:(].*', '', str(r.get('err')))[:40]
BASE = {'plain': 'out-58e00054b1', 'gav': 'out-gav-58e00054b1-SYNCHRONOUS'}
QF = {'main': 'queries', 'sem': 'queries_sem', 'r2': 'queries_r2', 'y': 'queries_y'}
tot = collections.Counter(); ex = []
for f in sorted(glob.glob('out-conc-58e00054b1/*.arc.jsonl.t*')):
    db, rest = f.split('/')[-1].split('-', 1); st = rest.split('.')[0]; t = f[-1]
    B = {r['id']: r for r in map(json.loads, open(f'{BASE[db]}/{st}.arc.jsonl'))}
    Q = {r['id']: r['q'] for r in map(json.loads, open(f'out-58e00054b1/{QF[st]}.jsonl'))}
    for r in map(json.loads, open(f)):
        b = B.get(r['id'])
        if b is None: k = 'no-baseline'
        elif ecls(r) == 'TIMEOUT' and ecls(b) != 'TIMEOUT': k = 'timeout'
        elif ecls(b) != ecls(r): k = f'outcome {ecls(b)} -> {ecls(r)}'
        elif b.get('ok') and canon(b.get('rows')) != canon(r.get('rows')): k = 'rows'
        else: k = 'same'
        tot[(db, k)] += 1
        if k not in ('same', 'timeout') and len(ex) < 12: ex.append((db, st, t, r['id'], k, Q.get(r['id'], '')[:150], canon(b.get('rows'))[:2] if b else None, canon(r.get('rows'))[:2]))
for (db, k), n in sorted(tot.items()): print(f'{db:6} {n:7d}  {k}')
for e in ex: print(e)

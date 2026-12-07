# REMOVE WHEN: see run-decl.sh. compare_decl.py BASE.jsonl DECL.jsonl CASES.jsonl: per case, the declared-type run against the plain-type
# run of the same build: outcome (ok / error class), rows, nodes, rels as multisets with @-metadata (RIDs) stripped, and rels_in (the
# target-side read-back) against the plain run's rels. Prints counts per kind and the first examples.
import json, sys, collections, re
def strip(v):
    if isinstance(v, dict): return {k: strip(x) for k, x in v.items() if not k.startswith('@')}
    if isinstance(v, list): return [strip(x) for x in v]
    return v
def ms(v): return sorted(json.dumps(strip(x), sort_keys=True) for x in (v or []))
def errc(r): return 'ok' if r.get('ok') else ('setup:' if 'setup_err' in r else '') + re.sub(r'[:].*', '', str(r.get('err', r.get('setup_err', '?'))))[:60]
base = {r['id']: r for r in map(json.loads, open(sys.argv[1]))}; decl = {r['id']: r for r in map(json.loads, open(sys.argv[2]))}
cases = {c['id']: c for c in map(json.loads, open(sys.argv[3]))}
kinds = collections.Counter(); ex = collections.defaultdict(list)
for cid, d in decl.items():
    b = base.get(cid); k = []
    if b is None: k.append('missing-base')
    else:
        if errc(b) != errc(d): k.append(f'outcome {errc(b)} -> {errc(d)}')
        elif b.get('ok') and ms(b.get('rows')) != ms(d.get('rows')): k.append('rows')
        if ms(b.get('nodes')) != ms(d.get('nodes')): k.append('nodes')
        if ms(b.get('rels')) != ms(d.get('rels')): k.append('rels')
        if 'rels_in' in d and ms(d.get('rels_in')) != ms(b.get('rels')): k.append('rels_in')
    key = ' + '.join(k) or 'same'; kinds[key] += 1
    if k and len(ex[key]) < 3: ex[key].append(cid)
for k, n in kinds.most_common(): print(f'{n:5d}  {k}')
for k, ids in ex.items():
    for cid in ids:
        c = cases[cid]; b = base[cid]; d = decl[cid]
        print(f'\n## {k} :: {cid}\nsetup: {c.get("setup","")[:300]}\nq: {c["q"]}\nplain: {errc(b)} rows={ms(b.get("rows"))[:4]} rels={len(b.get("rels") or [])}\ndecl : {errc(d)} rows={ms(d.get("rows"))[:4]} rels={len(d.get("rels") or [])} rels_in={len(d.get("rels_in") or [])}')

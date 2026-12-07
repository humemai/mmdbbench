#!/usr/bin/env python3
# REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
"""compare.py OUTDIR  -> OUTDIR/{class.jsonl,candidates.txt,summary.txt}. Reads OUTDIR/cases.jsonl and OUTDIR/{tx,auto}.jsonl (any that exist).
Classes (TinkerGraph is the oracle; tinkr = same graph seeded in reverse order, a disagreement with tink marks the case ORDER-DEP and removes it):
 AGREE | BOTH-ERROR | CANDIDATE (both ok, result or final graph differs) | ARC-ERROR-ONLY | TINKER-ERROR-ONLY (arc accepts)
 PARTIAL-ARC-TX (tx run, arc errored, final graph != start graph: not atomic/rolled back; counted inside BOTH-ERROR/ARC-ERROR-ONLY too as a flag)
 BOTH-ERROR-PARTIAL-DIFF (auto run, both errored, partial graphs differ; a note) | ORDER-DEP | TIMEOUT | SETUP"""
import json, sys, collections, os

O = sys.argv[1]
cases = {}
for l in open(f"{O}/cases.jsonl"):
    c = json.loads(l); cases[c['id']] = c
def G(x): return ['V:' + n for n in x['graph']['nodes']] + ['E:' + e for e in x['graph']['edges']] if x and 'graph' in x else None
def S(x): return ['V:' + n for n in x['start']['nodes']] + ['E:' + e for e in x['start']['edges']] if x and 'start' in x else None
def dd(a, b):
    ca, cb = collections.Counter(a), collections.Counter(b)
    return {'only_tink': sorted((ca - cb).elements())[:6], 'only_arc': sorted((cb - ca).elements())[:6]}
def bad(x): return x is None or 'setup_err' in x or x.get('timeout') or 'rb_err' in x

def classify(r, mode):
    T, R, A = r['tink'], r['tinkr'], r['arc']
    if T.get('timeout') or A.get('timeout'): return 'TIMEOUT', '', ''
    if 'rb_err' in A and not bad(T) and not bad(R) and 'setup_err' not in A and not A.get('timeout'): return 'CORRUPT-READBACK', 'arc could not read the graph back after the traversal: ' + A['rb_err'], 'arc ok=%s err=%s | tink ok=%s err=%s' % (A['ok'], A.get('err', ''), T['ok'], T.get('err', ''))
    if bad(T) or bad(A) or bad(R) or T['pre'] != A['pre'] or S(T) != S(A): return 'SETUP', (T.get('setup_err') or A.get('setup_err') or T.get('rb_err') or A.get('rb_err') or ''), ''
    # order dependence of the oracle
    if T['ok'] != R['ok'] or (T['ok'] and (T.get('res') != R.get('res') or G(T) != G(R))) or (not T['ok'] and mode != 'tx' and G(T) != G(R)): return 'ORDER-DEP', '', ''
    flags = []
    if T['ok'] and A['ok'] and (T['graph'].get('multi') or T['graph'].get('meta')) and not (A['graph'].get('multi') or A['graph'].get('meta')) and (T.get('res') != A.get('res') or G(T) != G(A)): return 'FEATURE-GAP', 'multi/meta-value in the TinkerGraph result graph (ArcadeDB features: no multi-properties, no meta-properties)', ''
    if mode in ('tx', 'cmd') and not A['ok'] and G(A) != S(A): flags.append('PARTIAL-ARC-TX')
    if T['ok'] and A['ok']:
        sub = []
        if T.get('res') != A.get('res'): sub.append('res')
        if G(T) != G(A): sub.append('graph')
        if not sub: return 'AGREE', '', ''
        if mode == 'cmd' and sub == ['res']: return 'CMD-RES-NOTE', 'row count differs', json.dumps({'res_tink': T.get('res'), 'res_arc': A.get('res')})
        return 'CANDIDATE', '+'.join(sub), json.dumps({'res_tink': T.get('res'), 'res_arc': A.get('res'), **(dd(G(T), G(A)) if 'graph' in sub else {})})
    if not T['ok'] and not A['ok']:
        if flags: return 'PARTIAL-ARC-TX', 'both-error', 'arc: ' + A['err'] + ' | tink: ' + T['err'] + ' | arc graph vs start ' + json.dumps(dd(S(A), G(A)))
        if mode != 'tx' and G(A) != G(T): return 'BOTH-ERROR-PARTIAL-DIFF', '', json.dumps(dd(G(T), G(A)))
        return 'BOTH-ERROR', '', ''
    if T['ok'] and not A['ok'] and ('Multiple properties on a vertex is not supported' in A['err'] or 'Adding properties to a vertex property is not supported' in A['err']): return 'ARC-UNSUPPORTED-FEATURE', ' '.join(flags), A['err']
    if T['ok'] and not A['ok']:
        return ('ARC-ERROR-ONLY', ' '.join(flags), 'arc: ' + A['err'] + ' | tink res: ' + json.dumps(T.get('res')))
    return 'TINKER-ERROR-ONLY', ' '.join(flags), 'tink: ' + T['err'] + ' | arc res: ' + json.dumps(A.get('res')) + ' ' + json.dumps(dd(G(T), G(A)))

summ = []; cand = []; allcls = {}
fam = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
for mode in ('tx', 'auto', 'cmd'):
    p = f"{O}/{mode}.jsonl"
    if not os.path.exists(p): continue
    dur = collections.Counter(); bothe = collections.Counter(); cnt = collections.Counter(); notes = collections.Counter(); pats = collections.OrderedDict(); errs = collections.Counter()
    rows = [json.loads(l) for l in open(p)]
    with open(f"{O}/class.{mode}.jsonl", 'w') as co:
        for r in rows:
            cls, sub, det = classify(r, mode); cnt[cls] += 1
            fam[mode][r['kind'].split('.')[0]][cls] += 1
            co.write(json.dumps({'id': r['id'], 'kind': r['kind'], 'cls': cls, 'sub': sub, 'q': r['q'], 'term': r['term'], 'detail': det}) + '\n')
            A = r['arc']
            if cls not in ('SETUP', 'TIMEOUT', 'ORDER-DEP'):
                if mode in ('auto', 'cmd') and 'g2' in A and G(A) != S(A): dur[('arc ok' if A['ok'] else 'arc error', 'visible to a second thread' if A['g2'] == A.get('graph') else 'pending in the writer thread only')] += 1
                if mode in ('auto', 'cmd') and A.get('txAfter'): notes['auto/cmd: ArcadeGraph left a transaction open after the traversal'] += 1
                if mode in ('auto', 'cmd') and 'g2' in A and A['g2'] != A.get('graph'): notes['auto/cmd: graph read from a second thread differs from the writer thread'] += 1
                if mode in ('auto', 'cmd') and not A['ok'] and G(A) != S(A): notes['auto/cmd: arc errored and the final graph != start graph (partial writes visible)'] += 1
                if mode in ('auto', 'cmd') and not r['tink']['ok'] and G(r['tink']) != S(r['tink']): notes['auto/cmd: tink errored and the final graph != start graph (partial writes visible)'] += 1
            if cls == 'BOTH-ERROR' and not r['kind'].startswith('fail'): bothe[(r['kind'], r['tink']['err'][:70], r['arc']['err'][:70])] += 1
            if cls in ('CANDIDATE', 'CORRUPT-READBACK', 'ARC-ERROR-ONLY', 'TINKER-ERROR-ONLY', 'PARTIAL-ARC-TX', 'BOTH-ERROR-PARTIAL-DIFF'):
                key = (cls, r['kind'], sub if cls == 'CANDIDATE' else '')
                if cls == 'ARC-ERROR-ONLY': key = (cls, r['kind'], '')
                if cls == 'ARC-ERROR-ONLY': errs[(r['kind'], A['err'][:110])] += 1
                pats.setdefault(key, []).append((r, sub, det))
    summ.append(f"=== mode {mode}: {len(rows)} cases, per class: " + ', '.join(f"{k}={v}" for k, v in sorted(cnt.items())))
    for k, v in sorted(notes.items()): summ.append(f"  note [{k}]: {v}")
    for (k1, k2), v in sorted(dur.items()): summ.append(f"  durability [{k1}, graph changed by the traversal, {k2}]: {v}")
    summ.append("  per family (class counts):")
    for f_, c_ in sorted(fam[mode].items()): summ.append(f"    {f_:6s} " + ' '.join(f"{k}={v}" for k, v in sorted(c_.items())))
    summ.append("  distinct patterns (class, template, sub): count, first case")
    for (cls, kind, sub), lst in pats.items():
        r, s_, det = lst[0]
        summ.append(f"   [{cls}] {kind} {sub} n={len(lst)} id={r['id']} term={r['term']} q={r['q']}")
        summ.append(f"       {det[:420]}")
        cand.append({'mode': mode, 'cls': cls, 'kind': kind, 'sub': sub, 'n': len(lst), 'id': r['id'], 'term': r['term'], 'q': r['q'], 'seed': cases[r['id']]['seed'], 'detail': det})
    if bothe:
        summ.append('  BOTH-ERROR outside the fail.* templates (template :: tink error :: arc error):')
        for (k, a_, b_), v in sorted(bothe.items()): summ.append(f'    {v:3d} {k} :: {a_} :: {b_}')
    if errs:
        summ.append("  ARC-ERROR-ONLY by template and message:")
        for (k, m), v in sorted(errs.items()): summ.append(f"    {v:3d} {k} :: {m}")
with open(f"{O}/candidates.txt", 'w') as f:
    for c in cand: f.write(json.dumps(c) + '\n')
open(f"{O}/summary.txt", 'w').write('\n'.join(summ) + '\n')
print('\n'.join(summ))

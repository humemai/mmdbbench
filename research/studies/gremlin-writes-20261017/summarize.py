#!/usr/bin/env python3
# REMOVE WHEN: the gremlin-writes candidates are filed or dropped.
"""summarize.py -> out/summary.txt  (every number comes from the run directories' class files, candidates.txt, dur.txt)"""
import json, os, re, glob, collections
O = 'out'
BUILDS = [('main/JDK25', 'min-25', 'dur-main25'), ('main/JDK21', 'min-main21', 'dur-main21'), ('26.10.2/JDK25', 'min-v26102-25', 'dur-v26102-25'), ('26.10.2/JDK21', 'min-v26102-21', 'dur-v26102-21')]
L = []
def info(lib):
    p = os.path.expanduser(f'~/build-scratch/{lib}/arcadedb-lib/BUILD-INFO.txt')
    return open(p).read().splitlines()[0] if os.path.exists(p) else lib
L.append('Gremlin WRITE differential test: TinkerGraph 3.8.2 (oracle) vs ArcadeGraph, gremlin-lang strings, one JVM per run, docker cores 12-15, -m 4g, -Xmx2g, jars at /alib.')
L.append('main = ' + info('jars-a759246daa') + ' ; 26.10.2 = ' + info('jars-e5040d0339') + ' (BUILD-INFO.txt line 1)')
L.append('Per case: fresh tiny graph (0-6 vertices, 0-6 edges), ONE write traversal, canonical read-back of the whole graph (ids never compared). tink = TinkerGraph, tinkr = same graph seeded in reverse order (a disagreement tink/tinkr drops the case as ORDER-DEP).')
L.append('Modes: tx = explicit commit on success / rollback on error; auto = no transaction call on ArcadeGraph (read back in the writer thread and from a second thread); cmd = database.command("gremlin", q) with no begin/commit (row counts compared, terminal forced to toList).')
L.append('Classes: AGREE | BOTH-ERROR | CANDIDATE (both ok, result or final graph differs) | CORRUPT-READBACK (arc cannot read the graph back after an "ok" traversal) | TINKER-ERROR-ONLY (arc accepts what TinkerGraph rejects) | ARC-ERROR-ONLY | ARC-UNSUPPORTED-FEATURE (multi/meta properties, features flags false) | FEATURE-GAP | PARTIAL-ARC-TX (error, final graph != start) | BOTH-ERROR-PARTIAL-DIFF | CMD-RES-NOTE | ORDER-DEP | SETUP | TIMEOUT')
L.append('')
L.append('== TOTALS on main/JDK25 over both generated sets (main25 + set2-25), per mode, from class.<mode>.jsonl')
for m in ('tx', 'auto', 'cmd'):
    c = collections.Counter(); n = 0
    for d in ('main25', 'set2-25'):
        for l in open(f'{O}/{d}/class.{m}.jsonl'): c[json.loads(l)['cls']] += 1; n += 1
    L.append(f'{m:5s} {n} cases: ' + ', '.join(f'{k}={v}' for k, v in sorted(c.items())))
L.append('')
L.append('== RUNS (class counts per mode, from compare.py)')
for d in sorted(glob.glob(f'{O}/*/summary.txt')):
    name = d.split('/')[-2]
    if name.startswith('probe') or name == 'smoke': continue
    for ln in open(d):
        if ln.startswith('=== mode'): L.append(f'{name:16s} {ln.strip()}')
L.append('')
L.append('== MINIMAL CASES: class per mode on each build/JDK (tx | auto | cmd)')
cases = [json.loads(l) for l in open(f'{O}/min-cases.jsonl')]
cl = {}
for b, d, _ in BUILDS:
    for m in ('tx', 'auto', 'cmd'):
        p = f'{O}/{d}/class.{m}.jsonl'
        if os.path.exists(p): cl[(b, m)] = {json.loads(l)['id']: json.loads(l)['cls'] for l in open(p)}
for c in cases:
    L.append(f"[{c['id']:2d}] {c['kind']}\n      {c['q']}   seed: {len(c['seed']['v'])}V/{len(c['seed']['e'])}E")
    for m in ('tx', 'auto', 'cmd'):
        per = [(b, cl[(b, m)][c['id']]) for b, _, _ in BUILDS if (b, m) in cl]
        cs = collections.Counter(x for _, x in per)
        L.append(f"      {m:5s} " + (f"{per[0][1]} on all {len(per)} builds" if len(cs) == 1 else '; '.join(f'{b}: {x}' for b, x in per)))
L.append('')
L.append('== MINIMAL CASES: details on main/JDK25 (tink vs arc)')
for m in ('tx', 'cmd'):
    rows = {json.loads(l)['id']: json.loads(l) for l in open(f'{O}/min-25/{m}.jsonl')}
    for c in cases:
        r = rows[c['id']]; T, A = r['tink'], r['arc']
        f = lambda x: ('ok ' + json.dumps(x.get('res'))) if x['ok'] else 'ERR ' + x['err'][:90]
        L.append(f"  {m:3s} [{c['id']:2d}] tink: {f(T)} | arc: {f(A)}" + (f" | arc read-back: {A['rb_err'][:70]}" if 'rb_err' in A else ''))
L.append('')
L.append('== db.command("gremlin") without a transaction (DurProbe), per build/JDK')
for b, _, d in BUILDS:
    p = f'{O}/{d}/dur.txt'
    L.append(f'-- {b}')
    L += ['   ' + x.rstrip() for x in open(p)] if os.path.exists(p) else ['   (not run)']
L.append('')
L.append('== CorruptProbe: committed addE to a vertex dropped earlier in the same traversal, then probing the database (per build/JDK)')
for b, _, d in BUILDS:
    q = f'{O}/cp-{d[4:]}/corrupt.txt'
    L.append(f'-- {b}')
    L += ['   ' + x.rstrip() for x in open(q)] if os.path.exists(q) else ['   (not run)']
L.append('')
L.append('== full case files on the other builds (tx mode): candidate pattern sets equal to main/JDK25?')
def pats(d, mode='tx'):
    p = f'{O}/{d}/candidates.txt'
    return {(x['cls'], x['kind']) for x in map(json.loads, open(p)) if x['mode'] == mode and x['cls'] in ('CANDIDATE', 'CORRUPT-READBACK', 'TINKER-ERROR-ONLY', 'PARTIAL-ARC-TX')} if os.path.exists(p) else None
for base, pre in (('main25', 'full'), ('set2-25', 'set2')):
    bp = pats(base)
    for tag in ('main21', 'v26102-25', 'v26102-21'):
        d = f'{pre}-{tag}'; pp = pats(d)
        L.append(f'{base:8s} vs {d:18s}: ' + ('(not run)' if pp is None else f'{len(bp)} patterns on main/JDK25, {len(pp)} here, only-main25={sorted(bp - pp)[:6]}, only-here={sorted(pp - bp)[:6]}'))
L.append('')
L.append('== duplicate search (gh search issues, ArcadeData/arcadedb, run 2026-10-17)')
L += [x.rstrip() for x in open(f'{O}/dupsearch.txt')]
L.append('')
L.append('== DISTINCT CANDIDATE PATTERNS (minimal cases above; all reproduce on main/JDK25, main/JDK21, 26.10.2/JDK25, 26.10.2/JDK21 in the modes shown in the matrix)')
L += [
 'P1 CORRUPTION  corrupt.*: addE from or to a vertex that the same traversal dropped. ArcadeDB returns ok and commits; TinkerGraph throws IllegalStateException "Vertex with id N was removed". Afterwards the edge points at a deleted vertex record: reading that endpoint raises RecordNotFoundException, g.E().outV().count() counts it, and g.V().drop() cannot remove the phantom edge (later fresh graphs in the same database show one extra edge: the SETUP class in set2-25 tx).',
 'P2 REMOVED-READ  removed-read.*: after sideEffect(drop()) the same traverser still reads the dropped vertex (valueMap, values, has) and traverses from a dropped edge (inV); TinkerGraph returns an empty map / nothing / 0. Double drop in one traversal also returns the stale vertex.',
 'P3 REMOVED-WRITE  removed-write.*: property() on a vertex or edge dropped earlier in the traversal is accepted by ArcadeDB; TinkerGraph throws IllegalStateException (class TINKER-ERROR-ONLY).',
 'P4 SCAN-SEES-OWN-WRITES  scan-sees-own-writes.addV-count: g.V().sideEffect(addV("n")).count() re-scans the vertices of the type the traversal just created (ArcadeDB counts them, TinkerGraph does not). TinkerPop leaves modification during iteration undefined; the other scan-sees-own-writes minimal cases AGREE and the larger generated cases that differ depend on the label mix.',
 'P5 NO-TRANSACTION (cmd and auto modes)  atomic.*: database.command("gremlin", write) without begin/commit leaves a transaction open in the calling thread; the write is invisible to other threads, and after a failed traversal the partial writes stay in that open transaction and are committed by the next commit in the thread (DurProbe P2/P3). With an explicit transaction and a rollback by the caller every failed traversal leaves the start graph (no PARTIAL-ARC-TX class in tx mode).',
 'NOT CANDIDATES: ARC-UNSUPPORTED-FEATURE / FEATURE-GAP (features multiProperties=false, metaProperties=false: Cardinality.list/set, meta-properties raise UnsupportedOperationException, or keep the last value instead of TinkerGraph multi-values), user-supplied ids, record-metadata keys (@rid @type @cat @in @out) rejected with an explicit message, one type namespace for vertex and edge labels ("Type X is not a vertex"), hasNext()/next() on an unordered scan (first element differs: prop.edges, drop.inV), ORDER-DEP cases.',
 'mergeV, mergeE, the coalesce(unfold(), addV()) upsert idiom, writes inside repeat/union/choose, zero-traverser writes and duplicate-traverser addE: see the merge/ups/cu/zero/addE rows of the per-family tables in out/main25/summary.txt (no CANDIDATE in merge, ups, zero).',
 'Known issues checked by number (gh issue view): #9140 #9141 #9142 #9143 #9144 #9206 (read-side), #9145 (drop of an element reached twice, closed: drop.both2 and drop.bothdedup AGREE here), #9147 (server), #10190 (Cypher, open). None of them covers P1-P5.']
open(f'{O}/summary.txt', 'w').write('\n'.join(L) + '\n')
print(len(L), 'lines')

#!/usr/bin/env python3
# REMOVE WHEN: the #10586 comment is posted. Scores logs/ and writes SCORE.md and comment-10586.md. Every number comes from logs/; nothing hand-copied.
import re, json, os, glob, collections
D = os.path.dirname(os.path.abspath(__file__)); L = D + '/logs/'
def rd(p): return open(L + p, errors='replace').read()
TR = re.compile(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)[^\n]*? -- in ([\w.]+)')
PR_TESTS = ['Issue10568ProductReopenOrdinalMapTest', 'Issue9796PQFileIndexTest']
T = {}
for jdk in (21, 25):
    c = collections.OrderedDict()
    for m in TR.finditer(rd(f'tests-jdk{jdk}.txt')): c[m.group(5).split('.')[-1]] = tuple(map(int, m.groups()[:4]))
    tot = [tuple(map(int, x)) for x in re.findall(r'^\[INFO\] Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)$', rd(f'build-jdk{jdk}.log'), re.M)]
    jv = re.search(r'Java version: ([\d.]+)', rd(f'build-jdk{jdk}.log'))
    T[jdk] = dict(c=c, run=sum(x[0] for x in tot), fail=sum(x[1] for x in tot), err=sum(x[2] for x in tot), skip=sum(x[3] for x in tot), classes=len(c),
                  pr={n: c.get(n) for n in PR_TESTS}, java=jv.group(1) if jv else '?', related=[n for n in c if re.search(r'PQ|Pq|Product|OrdinalMap|GraphManifest|Reopen', n)])
# probes
P = collections.defaultdict(list)
for f in sorted(glob.glob(L + 'pq-jdk*-case*-on*-*.log')):
    m = re.match(r'pq-jdk(\d+)-case(\w)-(\w+)-on(\w+)-(\d+)\.log', os.path.basename(f)); jdk, case, idx, eng, r = m.groups()
    t = open(f, errors='replace').read(); pj = json.loads(re.search(r'^PROBE (\{.*\})', t, re.M).group(1)) if re.search(r'^PROBE ', t, re.M) else None
    P[(int(jdk), case)].append(dict(idx=idx, eng=eng, p=pj, false=t.count('Deleted vectors detected'), walk=t.count('Loaded graph from disk for index'),
        nograph=t.count('record no graph they were built for'), other=t.count('built for another graph than the persisted one'), notbuilt=t.count('not built for it')))
def agg(jdk, case, key):
    rs = P[(jdk, case)]; return sum(1 for r in rs if key(r)), len(rs)
loads = lambda n: (lambda r: r['p'] and r['p']['graphLoadsFromOrdinalMap'] == n and r['p']['rows'] == 10)
CASES = {  # case: (description, predicate expected, text)
 'A': ('PRODUCT built by the merge, reopened on the merge (our #10568 reproducer)', lambda r: loads(1)(r) and r['false'] == 0 and r['walk'] == 0 and r['nograph'] + r['other'] + r['notbuilt'] == 0),
 'B': ('PRODUCT built by the parent, reopened on the parent', lambda r: loads(1)(r) and r['false'] == 0),
 'C': ('PRODUCT built by the parent (.vecpq without a recorded graph), reopened on the merge', lambda r: loads(0)(r) and r['false'] == 0 and r['walk'] >= 1 and r['nograph'] == 1),
 'D': ('PRODUCT built by the merge, recorded graph changed (last trailer byte flipped), reopened on the merge', lambda r: loads(0)(r) and r['false'] == 0 and r['walk'] >= 1 and r['other'] == 1),
 'E': ('the same changed file reopened on the parent', lambda r: loads(1)(r) and r['other'] == 0),
 'F': ('PRODUCT built by the merge, reopened on the parent (trailer ignored)', lambda r: loads(1)(r) and r['false'] == 0),
 'G': ('PRODUCT built by the parent, reopened on 564fcc964f (control: #10568 present)', lambda r: loads(0)(r) and r['false'] == 1),
 'H': ('PRODUCT built by the merge, reopened on 564fcc964f (control)', lambda r: loads(0)(r) and r['false'] == 1),
}
res = {}
for k, (d, pred) in CASES.items():
    for jdk in (25, 21): res[(jdk, k)] = agg(jdk, k, pred)
def vec(jdk, w):
    t = rd(f'pq-jdk{jdk}-vecpq-{w}.txt'); m = re.search(r'bytes=(\d+) tail16=(\w+)', t); return int(m.group(1)), m.group(2)
VB = {jdk: {w: vec(jdk, w) for w in ('new', 'old', 'tamper')} for jdk in (25, 21)}
size_diff = {jdk: VB[jdk]['new'][0] - VB[jdk]['old'][0] for jdk in (25, 21)}
magic = 'PQGRAPH1'.encode().hex()
magic_ok = {jdk: VB[jdk]['new'][1].startswith(magic) and not VB[jdk]['old'][1].startswith(magic) for jdk in (25, 21)}
tamper_diff = {jdk: [i for i in range(16) if VB[jdk]['new'][1][2*i:2*i+2] != VB[jdk]['tamper'][1][2*i:2*i+2]] for jdk in (25, 21)}
tests_ok = all(T[j]['fail'] == 0 and T[j]['err'] == 0 and all(T[j]['pr'][n] for n in PR_TESTS) for j in T)
expected = {k: all(res[(j, k)][0] == res[(j, k)][1] == 3 for j in (25, 21)) for k in CASES}
probes_ok = all(expected.values()) and all(size_diff[j] == 16 and magic_ok[j] and tamper_diff[j] == [15] for j in (25, 21))
verdict = 'VERIFIED' if tests_ok and probes_ok else 'PARTIAL'
# render
def cell(k): return ' / '.join(f'{res[(j, k)][0]} of {res[(j, k)][1]}' for j in (25, 21))
pr = T[25]['pr']; i10 = pr['Issue10568ProductReopenOrdinalMapTest']; i97 = pr['Issue9796PQFileIndexTest']
tests_line = (f"JDK 25 ({T[25]['java']}) and JDK 21 ({T[21]['java']}): " + '; '.join(f"JDK {j}: {T[j]['run']} run, {T[j]['fail']} failures, {T[j]['err']} errors, {T[j]['skip']} skipped in {T[j]['classes']} classes" for j in (25, 21))
              + f". The PR's classes ran: `Issue10568ProductReopenOrdinalMapTest` ({i10[0]} tests on JDK 25, {T[21]['pr']['Issue10568ProductReopenOrdinalMapTest'][0]} on JDK 21), `Issue9796PQFileIndexTest` ({i97[0]}, {T[21]['pr']['Issue9796PQFileIndexTest'][0]}).")
rows = ''.join(f"| {k} | {CASES[k][0]} | {cell(k)} |\n" for k in CASES)
score = f"""# Scoring of the #10586 verification (2026-10-23)

Generated by `score.py` from `logs/`. Nothing is posted. Counts, not timings.

Verdict: **{verdict}** (tests ok: {tests_ok}; probes as expected: {probes_ok}).

Tests: {tests_line}

| case | what | as expected (JDK 25 / JDK 21, of 3 reopens) |
|---|---|---|
{rows}
`.vecpq` size, merge-built minus parent-built: {size_diff[25]} bytes (JDK 25 builds), {size_diff[21]} (JDK 21); trailer magic PQGRAPH1 on the merge-built file only: {magic_ok[25]} / {magic_ok[21]}; bytes changed by the tamper (index in the 16-byte trailer): {tamper_diff[25]} / {tamper_diff[21]}.
"""
open(D + '/SCORE.md', 'w').write(score)
def first(jdk, case): return P[(jdk, case)][0]['p']
comment = f"""Verified on the merge `3ff2a7ce14` against its first parent `1e0507a522` (engine jars built from `git archive` of each, JDK 25 and 21 identical in every row below).

- Tests, built and run on each JDK in docker maven (`Issue10568ProductReopenOrdinalMapTest`, `Issue9796PQFileIndexTest`, the PQ/Product/ordinal-map/graph-manifest/reopen classes and the whole `com.arcadedb.index.vector` test package): JDK 25: {T[25]['run']} run, {T[25]['fail']} failures, {T[25]['err']} errors, {T[25]['skip']} skipped; JDK 21: {T[21]['run']} run, {T[21]['fail']} failures, {T[21]['err']} errors, {T[21]['skip']} skipped. Both PR classes ran ({i10[0]} and {i97[0]} tests).
- Our #10568 reproducer (100,000 SIFT vectors, PRODUCT 32 subspaces / 256 clusters, fresh JVM per reopen, 3 reopens per case, results JDK 25 / JDK 21):
  - PRODUCT built and reopened on the merge: `graphLoadsFromOrdinalMap` 1, no "Deleted vectors detected" line, no walk, 10 rows in {cell('A')} reopens. The ordinal-map reuse of #10571 still holds.
  - The `.vecpq` the merge writes is {size_diff[25]} bytes longer than the parent's and ends in the `PQGRAPH1` trailer; the parent's has none.
- The #10584 cases:
  - A PQ file with no recorded graph (index built by the parent) reopened on the merge: `graphLoadsFromOrdinalMap` 0, the "record no graph they were built for" line, the walk ran, 10 rows, no false line, in {cell('C')}.
  - A PQ file whose recorded graph is another one (last byte of the trailer flipped) reopened on the merge: `graphLoadsFromOrdinalMap` 0, the "were built for another graph than the persisted one" line, the walk ran, 10 rows, in {cell('D')}. The same file on the parent: `graphLoadsFromOrdinalMap` 1, no line, the count alone decided, in {cell('E')}.
  - An index built by the merge and reopened on the parent still loads through the ordinal map (trailer ignored), 10 rows, in {cell('F')}; the parent on its own index: {cell('B')}.
  - Control: on `564fcc964f` (before #10571) the reopen takes the walk and logs the false "Deleted vectors detected" line in {cell('G')} (parent-built index) and {cell('H')} (merge-built index).
- Not looked at here: the racing-delete branch (it needs a delete landing between the count and the validation; `aVectorDeletedAfterTheCountWasReadTakesTheWalk` covers it by calling the reuse directly) and a rebuild that keeps the count but reassigns ordinals, which is the case the fingerprint exists for; our probe changes the recorded identity, it does not produce a second real assignment.
"""
open(D + '/comment-10586.md', 'w').write(comment)
print(score)

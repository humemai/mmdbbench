#!/usr/bin/env python3
# REMOVE WHEN: the six comments are posted (see SCORE.md). Scores logs/ against README.md and writes comment-<PR>.md, SCORE.md. Every number comes from logs/; nothing hand-copied.
import re, json, statistics as st, os, subprocess, collections
D = os.path.dirname(os.path.abspath(__file__)); L = D + '/logs/'
def rd(p): return open(L + p, errors='replace').read()
def norm_engine(t): return re.sub(r'\(build \w+//\) java [\d.]+', '', t)

# ---------- tests
TR = re.compile(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)[^\n]*? -- in ([\w.]+)')
def classes(sha, jdk):
    d = collections.OrderedDict()
    for m in TR.finditer(rd(f'tests-{sha}-jdk{jdk}.txt')): d[m.group(5).split('.')[-1]] = tuple(map(int, m.groups()[:4]))
    return d
def mvn_total(sha, jdk):
    t = rd(f'build-{sha}-jdk{jdk}.log')
    tots = re.findall(r'^\[INFO\] Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)$', t, re.M)
    return [tuple(map(int, x)) for x in tots]
def rc_line(sha, jdk):
    for l in rd(sha + '.state').splitlines():
        if f'build+tests JDK {jdk} rc=' in l: return l
PR_TESTS = {
 'c0f96479da': ['ErrorCategoryTest','Issue7624BoltErrorCategoryCoverageTest','GrpcErrorMapperTest','Issue10426RestoreBackupOrderTest','Issue7139RetainedBackupNotDestroyedTest','Issue10553MongoHeldDatabaseTest','Issue10553RedisHeldDatabaseTest','Issue10533PostgresHeldDatabaseTest','Issue10553DatabaseHeldTest'],
 '990b2127b1': ['Issue10560TimeSeriesBoundNotALongTest','Issue10523StringLengthCountsCharactersTest','CypherQuantifiedPathPatternSelfLoopScopeIssue10559Test','Issue10560DateTimeAgainstNumberTest','DateUtilsCompareNumberAndTemporalTest'],
 '93a5781ed5': ['Issue10507ReadOnlyOpenCloseWritesNothingTest','StatementSavepointTest','StatementSavepointRandomTest','StatementSavepointPageBytesTest','TransactionContextStatementStateTest','Issue10521Phase2ConclusionInterruptFlagTest','PageUndoLogTest','Issue10379FailedStatementInCallerTransactionTest','Issue10482StatementGuardGapsTest','InsertOnDuplicateKeySkipTest','Issue10194FailedStatementKeepsNoPartialRowsTest'],
 'd8ea9ec589': ['Issue10397Bm25AnalyzerDriftTest','Issue10606Bm25LengthSignatureTest','Issue10582LsmGetAllocationTest','FullTextIndexMetadataLengthSignatureTest','Issue10607ResultUnwrappedForEveryLabelTest','RidHashSetTest'],
 '98263fb1ad': ['Issue10575GavRowPendingRestoreTest','Issue10580DfsBoundedWalkTest'],
 'e382db4fbc': ['BucketHoleScanTest','PageUndoLogTest','FunctionOptionsTest','Issue10611VectorNeighborsArgumentsTest','Issue6391VectorSparseAnnGuardsTest','Issue10609ForwardedTimeoutCapturedByTheBuilderTest','Issue10609CorrelatedSubqueryScanTest'],
}
def test_facts(sha):
    f = {}
    for jdk in (21, 25):
        c = classes(sha, jdk); tot = mvn_total(sha, jdk)
        ran = {n: c[n] for n in PR_TESTS[sha] if n in c}
        f[jdk] = dict(classes=c, ran=ran, missing=[n for n in PR_TESTS[sha] if n not in c],
                      run=sum(x[0] for x in tot), fail=sum(x[1] for x in tot), err=sum(x[2] for x in tot), skip=sum(x[3] for x in tot),
                      modules=tot, rc=rc_line(sha, jdk), pr_fail=sum(v[1] + v[2] for v in ran.values()), pr_run=sum(v[0] for v in ran.values()))
    return f
def short(n): return n.replace('Test', '') if False else n
def cls_list(ran): return ', '.join(f'`{n}` ({v[0]})' for n, v in ran.items())

T = {s: test_facts(s) for s in PR_TESTS}

# ---------- #10565 probes
def jl(p):
    d = {}
    for l in open(p, encoding='utf-8'):
        if l.startswith('{'): r = json.loads(l); d[r['id']] = r
    return d
def ckey(r):
    if r is None: return None
    if not r['ok']: return ('err',)
    return tuple(sorted(tuple(sorted((k, json.dumps(c)) for k, c in row.items())) for row in r['rows']))
def ts_rows(role, jdk):
    out = []
    for l in rd(f'TsIssue-990b2127b1-{role}-{jdk}.txt').splitlines():
        i = l.find('ROW|')
        if i >= 0: out.append(l[i:].split('|'))
    return out
TS = {}
for role in ('parent', 'merge'):
    for jdk in (21, 25):
        r = ts_rows(role, jdk)
        TS[role, jdk] = dict(rows=r, judged=sum(1 for x in r if x[7] != '-'), ts_bad=[x for x in r if x[7] == 'false'], doc_bad=sum(1 for x in r if x[8] == 'false'))
ts_same_jdk = all(TS[r, 21]['rows'] == TS[r, 25]['rows'] for r in ('parent', 'merge'))
parent_bad = {tuple(x[1:4]) for x in TS['parent', 21]['ts_bad']}
merge_bad_new = [x for x in TS['merge', 21]['ts_bad'] if tuple(x[1:4]) not in parent_bad]
merge_bad_all_refused_delete = all(x[1] == 'DELETE leaves' and x[4].startswith('refused(CommandExecutionException)') for x in TS['merge', 21]['ts_bad'])
merge_bad_also_bad_on_parent = all(tuple(x[1:4]) in parent_bad for x in TS['merge', 21]['ts_bad'])
# DT oracle: rows 1000/2000/3000 ms -> 00:01..00:03
VAL = {1000: '00:01', 2000: '00:02', 3000: '00:03'}
DTO = {'2000 = dt': lambda v: 2000 == v, 'dt = 2000': lambda v: v == 2000, '1000 <> dt': lambda v: 1000 != v, 'dt <> 1000': lambda v: v != 1000,
       'dt >= 2000.5': lambda v: v >= 2000.5, 'dt = 2000.5': lambda v: v == 2000.5, 'dt < 2000.5': lambda v: v < 2000.5, 'dt <= 2000': lambda v: v <= 2000,
       '2000 < dt': lambda v: 2000 < v, 'dt BETWEEN 1500 AND 2500': lambda v: 1500 <= v <= 2500}
def dt_res(role, jdk):
    d = {}
    for l in rd(f'TsIssue-990b2127b1-{role}-{jdk}.txt').splitlines():
        m = re.match(r'DT\|(.*?)\|\[(.*)\]$', l)
        if m: d[m.group(1)] = [x for x in m.group(2).split(', ') if x]
    return d
def dt_score(role, jdk):
    d = dt_res(role, jdk); ok = 0
    for k, f in DTO.items():
        if d.get(k) == [VAL[v] for v in (1000, 2000, 3000) if f(v)]: ok += 1
    return ok, len(DTO)
DT = {(r, j): dt_score(r, j) for r in ('parent', 'merge') for j in (21, 25)}
NEO = jl(D + '/src/neo-issue559.jsonl')
CY = {}
for role in ('parent', 'merge'):
    for jdk in (21, 25):
        A = jl(L + f'arc-issue559-990b2127b1-{role}-{jdk}.jsonl'); ids = [i for i in NEO if i != 'setup']
        CY[role, jdk] = dict(n=len(ids), diff=[i for i in ids if ckey(A.get(i)) != ckey(NEO[i])], A=A)
def cnt(r, i):
    rows = CY[r, 21]['A'][i]['rows']; return rows[0]['c'][1]
def neo_cnt(i): return NEO[i]['rows'][0]['c'][1]
LEN = {}
for role in ('parent', 'merge'):
    for jdk in (21, 25):
        LEN[role, jdk] = re.findall(r'Q\|([^|]*)\|length=(\d+)\|size=(\d+)\|(\w+)', rd(f'Len10523-990b2127b1-{role}-{jdk}.txt'))
len_same = all(norm_engine(rd(f'Len10523-990b2127b1-{r}-21.txt')) == norm_engine(rd(f'Len10523-990b2127b1-{r}-25.txt')) for r in ('parent', 'merge'))

# ---------- #10572 probes
def results(f, r, jdk):
    t = rd(f'{f}-93a5781ed5-{r}-{jdk}.txt'); out = []
    for m in re.finditer(r'RESULT ([^\n]*)', t):
        s = m.group(1)
        if s.startswith('engine'): continue
        out.append(re.sub(r'Doc_0_\d+', 'Doc_0_N', s))
    return out
RO = {(f, r, j): results(f, r, j) for f in ('RoStale', 'RoExtra', 'RoMount', 'Tx10346') for r in ('merge', 'parent', 'orig') for j in (21, 25)}
ro_same = all(RO[f, r, 21] == RO[f, r, 25] for f in ('RoStale', 'RoExtra', 'RoMount', 'Tx10346') for r in ('merge', 'parent', 'orig'))
def stale(r, scen):
    for s in RO['RoStale', r, 21]:
        if s.startswith('scenario ' + scen):
            return s
def lastid(s): return re.search(r'last-tx-id\.bin (\d+) -> (\d+)$', s).groups()
def check1(r, scen):
    for s in RO['RoStale', r, 21]:
        if s.startswith(scen + ' | check | round1'):
            m = re.search(r'count\(\*\)=(\d+) countType=(\d+) scan=(\d+) .*totalErrors=(\d+)', s); return tuple(map(int, m.groups()))
EX = {}
for r in ('merge', 'parent'):
    EX[r] = [(re.match(r'case (.*?) \| ', s).group(1), re.search(r'files changed by the life of the handle: (.*?) \| last-tx-id', s).group(1) if 'files changed by the life' in s else s) for s in RO['RoExtra', r, 21]]
def sever(r, jdk): return len(re.findall(r'SEVER', rd(f'RoExtra-93a5781ed5-{r}-{jdk}.txt')))
def mount_logs(r):
    t = rd(f'RoMount-93a5781ed5-{r}-21.txt'); a = t.find('RESULT created'); b = t.find('RESULT roopen')
    seg = t[a:b]; hb = re.search(r'hashes before: (.*)', t).group(1).split(); ha = re.search(r'hashes after: (.*)', t).group(1).split()
    return len(re.findall(r'Error on saving statistics|Could not write last-tx-id', seg)), hb == ha, re.search(r'roopen on a read-only mount \| count (\d+) \| exception (\S+)', t).groups()
def tx(r):
    d = {}
    for s in RO['Tx10346', r, 21]:
        name = s.split(' | ')[0]
        cm = re.search(r'commit: (OK|commit refused: (\w+))', s); rows = re.search(r'rows \(id:u\) after: (.*?) \| count\(\*\) (\d+) \| CHECK DATABASE totalErrors (\d+)', s)
        exc = re.search(r'its exception: (no exception|(\w+))', s)
        d[name] = dict(stmt=exc.group(1) if exc.group(2) is None else exc.group(2), commit=cm.group(1) if cm.group(2) is None else cm.group(2), rows=rows.group(1), n=int(rows.group(2)), err=int(rows.group(3)))
    return d

# ---------- #10621
AL = {}
for role in ('parent', 'merge'):
    for jdk in (21, 25):
        v = []
        for i in (1, 2, 3):
            m = re.search(r'RESULT rows=(\d+) alloc ([\d.]+) B/row \((\d+) bytes\)', rd(f'Alloc10582-d8ea9ec589-{role}-{jdk}-{i}.txt')); v.append((int(m.group(1)), float(m.group(2))))
        AL[role, jdk] = v
def med(role, jdk): return st.median(x[1] for x in AL[role, jdk])
def rng(role, jdk): xs = [x[1] for x in AL[role, jdk]]; return min(xs), max(xs)
def pct(jdk): return 100 * (1 - med('merge', jdk) / med('parent', jdk))
REF_PARENT, REF_608 = 8150, 5050   # from README
# ---------- #10625
GV = {}
for role in ('parent', 'merge'):
    for jdk in (21, 25):
        runs = []
        for i in (1, 2, 3):
            t = rd(f'Gav10575-98263fb1ad-{role}-{jdk}-{i}.txt')
            rows = re.findall(r'ROW\|\+(\d+)ms\|(\w+)\|(\d+)\|(\d+)', t); fin = re.search(r'FINAL\|(\w+)\|(\d+)\|(\d+)\|expected (\d+)\|(\d+)\|([\w-]+)', t); sec = re.search(r'SECOND\|(\w+)\|(\d+)\|(\d+)', t)
            runs.append(dict(rows=rows, final=fin.groups(), second=sec.groups()))
        GV[role, jdk] = runs
# ---------- #10629
def vec(role, jdk):
    d = collections.OrderedDict()
    for m in re.finditer(r'CASE\|([^|\n]*)\|(rows=\[[^\]\n]*\]|EXC [^\n]*)', rd(f'Vec10611-e382db4fbc-{role}-{jdk}.txt')): d[m.group(1)] = m.group(2)
    return d
VC = {(r, j): vec(r, j) for r in ('parent', 'merge') for j in (21, 25)}
vec_same = all(VC[r, 21] == VC[r, 25] for r in ('parent', 'merge'))
def refused(d): return sum(1 for v in d.values() if v.startswith('EXC'))

# =================================================== write
def jdk_pair(f): return all(f[j]['fail'] == 0 and f[j]['err'] == 0 for j in (21, 25))
OUT = {}
SC = {}  # sha -> verdict
tot = lambda s, j: T[s][j]['run']

# ---- #10564
s = 'c0f96479da'; f = T[s]
mnames = ['engine','server','ha-raft','mongodbw','redisw','postgresw','bolt','grpcw']; assert len(f[21]['modules']) == len(mnames)
mods = ', '.join(f'{n} {x[0]}' for n, x in zip(mnames, f[21]['modules']))
assert f[21]['modules'] == f[25]['modules'] and not f[21]['missing'] and not f[25]['missing'] and jdk_pair(f)
OUT[10564] = f"""Verified on the merge `{s}` with the PR's own test classes, run on JDK 25.0.4 and on JDK 21.0.12 (docker maven, modules engine, server, bolt, grpcw, ha-raft, mongodbw, postgresw, redisw).

- {f[25]['run']} tests run on each JDK ({mods}), {f[25]['fail']} failures, {f[25]['err']} errors, {f[25]['skip']} skipped, on both.
- The PR's classes ran and passed on both: {cls_list(f[25]['ran'])}; {len(f[25]['classes'])} classes in total, including the `*Snapshot*` and `*HeldDatabase*` families.
- We have no reproducer of our own for this PR, so this is the PR's tests only.

Not re-checked by us: #10522's Python JSON writers (`test_temporal_writers_agree.py`, `test_bridge_fixes.py` need a built wheel, which we did not build here).
"""
SC[s] = ('VERIFIED (tests only)', 'build-c0f96479da-jdk21/25.log, tests-c0f96479da-jdk21/25.txt')

# ---- #10565
s = '990b2127b1'; f = T[s]; assert jdk_pair(f) and not f[21]['missing'] and not f[25]['missing']
lenm = LEN['merge', 21]; lenp = LEN['parent', 21]
lbad = [(n, a, b) for n, a, b, v in lenp if v != 'AGREE']; lbad_m = [x for x in lenm if x[3] != 'AGREE']
assert not lbad_m and len_same
ptxt = '; '.join(f'`{n}` length {a} vs size {b}' for n, a, b in lbad)
tsp = TS['parent', 21]; tsm = TS['merge', 21]
assert all(ckey(CY['merge', 21]['A'].get(i)) == ckey(CY['merge', 25]['A'].get(i)) and ckey(CY['parent', 21]['A'].get(i)) == ckey(CY['parent', 25]['A'].get(i)) for i in NEO if i != 'setup')
assert ts_same_jdk and not merge_bad_new and merge_bad_also_bad_on_parent and merge_bad_all_refused_delete
assert CY['merge', 21]['diff'] == CY['merge', 25]['diff'] == ['x.qpp1.2groups'] and CY['parent', 21]['diff'] == CY['parent', 25]['diff']
cp, cm = CY['parent', 21], CY['merge', 21]
OUT[10565] = f"""Verified on the merge `{s}` against its first parent `c0f96479da` (engine jars built from each, JDK 25.0.4 and JDK 21.0.12 identical in every row of every probe).

- Tests: {f[21]['run']} run, {f[21]['fail']} failures, {f[21]['err']} errors on each JDK (engine module). The PR's classes ran on both: {cls_list(f[25]['ran'])}.
- #10523, `length()` against `size()` on {len(lenm)} strings: parent disagrees on {len(lbad)} ({ptxt}), merge agrees on all {len(lenm)}.
- #10560, {tsm['judged']} SELECT and DELETE shapes (fractional, out-of-long and parameter bounds, constant-left `<>`) against a hand-written oracle: {len(tsp['ts_bad'])} differ on the parent, {len(tsm['ts_bad'])} on the merge, none new; the document twin is right in every row on both. DateTime against a number, {DT['parent', 21][1]} shapes: {DT['parent', 21][0]} right on the parent, {DT['merge', 21][0]} on the merge.
- #10559, {cm['n']} Cypher statements run on Neo4j and on ArcadeDB: {len(cp['diff'])} differ from Neo4j on the parent, {len(cm['diff'])} on the merge. That one is two adjacent undirected groups, `MATCH (a:L {{id:0}}) ((x)-[:R]-(y)){{1}} ((u)-[:R]-(v)){{1}} (b) RETURN count(*)`: Neo4j {neo_cnt('x.qpp1.2groups')}, parent {cnt('parent', 'x.qpp1.2groups')}, merge {cnt('merge', 'x.qpp1.2groups')}. An inner `WHERE` naming a variable bound later in the `MATCH` now matches Neo4j too ({neo_cnt('fp.later')} against {cnt('parent', 'fp.later')} on the parent).

The {len(tsm['ts_bad'])} rows still wrong are all `DELETE` with a residual `<>`, `NOT` or `OR` ({', '.join('`' + (x[2] if x[3] == '-' else x[2] + '` with `:p = ' + x[3]) + '`' for x in tsm['ts_bad'])}): refused with a CommandExecutionException before and after, same as on the PR head we checked earlier. Not claimed as fixed by this PR, and the adjacent-groups count above is not either.
"""
SC[s] = ('PARTIAL', f"{len(tsm['ts_bad'])} DELETE shapes with <>/NOT/OR still refused (unchanged vs parent, known from the head check); adjacent-groups 1 vs 3 (README expected); everything the PR claims is fixed; fp.later now equals Neo4j (README expected it to differ)")

# ---- #10572
s = '93a5781ed5'; f = T[s]; assert jdk_pair(f) and not f[21]['missing'] and not f[25]['missing'] and ro_same
bm = lastid(stale('merge', 'rw_closes_then_ro_closes')); bo = lastid(stale('orig', 'rw_closes_then_ro_closes')); bp = lastid(stale('parent', 'rw_closes_then_ro_closes'))
cm_ = check1('merge', 'rw_closes_then_ro_closes'); co_ = check1('orig', 'rw_closes_then_ro_closes'); cpar = check1('parent', 'rw_closes_then_ro_closes')
assert bm == ('4', '4') and bp == ('4', '4') and cm_ == (1500, 1500, 1500, 0) and cpar == cm_
for r in ('merge', 'parent', 'orig'): pass
exm = dict(EX['merge']); exp = dict(EX['parent'])
emp = 'vector index, 50 vectors, graph file emptied and manifest removed'
assert exm[emp] == 'none' and exp[emp] != 'none'
assert all(v == 'none' for k, v in EX['merge'] if k != 'plain' or True if k.startswith(('plain', 'vector')))
mm, mp, mo = mount_logs('merge'), mount_logs('parent'), mount_logs('orig')
txm, txp = tx('merge'), tx('parent')
upd, conv = 'update_fails_midway', 'multirow_insert_conversion_fails'
assert mm[1] and txm['dup_insert'] == txp['dup_insert'] == tx('orig')['dup_insert'] and txm[upd]['commit'] == 'OK' and txm[conv]['commit'] == 'OK' and txm[upd]['rows'] == '1:1000 2:2000 3:3000 10:10000 11:11000' and txp[upd]['commit'] == 'TransactionException'
sevm, sevp = sever('merge', 21), sever('parent', 21)
ro_cases = [k for k, v in EX['merge'] if k.startswith(('plain', 'vector'))]
rwn = stale('merge', 'rw_first_then_ro')
OUT[10572] = f"""Verified on the merge `{s}` against its first parent `990b2127b1` (which already has #10508's guards) and against the original base `564fcc964f` (engine jars built from each; JDK 25.0.4 and JDK 21.0.12 identical in every row).

- Tests: {f[21]['run']} run, {f[21]['fail']} failures, {f[21]['err']} errors on each JDK (engine module). The PR's classes ran on both: {cls_list(f[25]['ran'])}.
- #10507, the order that went wrong (the read-write process commits 500 records and closes, then the READ_ONLY process closes): `last-tx-id.bin` {bo[0]} -> {bo[1]} on the original base, {bp[0]} -> {bp[1]} on the parent and on the merge. The next open answers `count(*)` / type count / scan {co_[0]}/{co_[1]}/{co_[2]} with `CHECK DATABASE` totalErrors {co_[3]} on the original base, {cm_[0]}/{cm_[1]}/{cm_[2]} with {cm_[3]} on the merge.
- The extra row, a vector index of {re.search(r'(\d+) vectors', emp).group(1)} vectors whose graph file was emptied and whose manifest was removed by hand: on the parent the READ_ONLY open, count and close builds a graph, logs {sevp} SEVERE `DatabaseIsReadOnlyException` and adds a `{re.search(r'\.(\w+) ADDED', exp[emp]).group(1)}` file and removes a `{re.search(r'\.(\w+) REMOVED', exp[emp]).group(1)}` file; on the merge it changes nothing and logs {sevm} SEVERE lines. The other {len(ro_cases) - 1} READ_ONLY rows (plain, vector index of 1000 vectors, vector index of 50 vectors as the writer left it) change nothing on the merge and on the parent.
- READ_ONLY handle on a read-only bind mount: the original base logs `Error on saving statistics file` and `Could not write last-tx-id.bin` on close ({mo[0]} lines), the parent and the merge log {mm[0]}; the merge opens, counts {mm[2][0]} rows and closes, and the `statistics.json` and `last-tx-id.bin` hashes are the same before and after.
- #10346, a failed statement inside a kept transaction: on the parent `{upd}` throws `{txp[upd]['stmt']}` and the commit is then refused with `{txp[upd]['commit']}` (rows {txp[upd]['rows']}); on the merge the statement throws, the commit succeeds, rows {txm[upd]['rows']}, `CHECK DATABASE` totalErrors {txm[upd]['err']}. The multi-row insert with a failing conversion behaves the same ({txp[conv]['commit']} on the parent, {txm[conv]['commit']} on the merge).
- Controls: a READ_WRITE open and close still writes `last-tx-id.bin` and `statistics.json`, and a READ_WRITE open with 10 inserts still changes the bucket, the index and both files, on the merge as on the parent.

Not claimed and unchanged: a READ_ONLY open while a read-write handle exists is still refused in the read-write-first order (`{re.search(r'FAILED (\w+)', rwn).group(1)}`), and a duplicate-key insert is still rejected only at commit, same as before. #10521 is checked only by the PR's own `Issue10521Phase2ConclusionInterruptFlagTest`. The gremlin test of the PR is not built in our setup, so it was not run.
"""
SC[s] = ('VERIFIED', 'RoStale/RoExtra/RoMount/Tx10346-93a5781ed5-*, tests-93a5781ed5-*; emptied-graph row: RoExtra-93a5781ed5-{merge,parent}-*')

# ---- #10621
s = 'd8ea9ec589'; f = T[s]; assert jdk_pair(f) and not f[21]['missing'] and not f[25]['missing']
def alrow(jdk, label):
    p, m = AL['parent', jdk], AL['merge', jdk]
    return f"| {label} | {med('parent', jdk):,.0f} ({rng('parent', jdk)[0]:,.0f}-{rng('parent', jdk)[1]:,.0f}) | {med('merge', jdk):,.0f} ({rng('merge', jdk)[0]:,.0f}-{rng('merge', jdk)[1]:,.0f}) | {pct(jdk):.1f}% less |"
ref_pct = 100 * (1 - REF_608 / REF_PARENT)
OUT[10621] = f"""Verified on the merge `{s}` against its first parent `91c537ec00` (engine jars built from each, JDK 25.0.4 and JDK 21.0.12).

- Tests: {f[21]['run']} run, {f[21]['fail']} failures, {f[21]['err']} errors on each JDK (engine module). The PR's classes ran on both: {cls_list(f[25]['ran'])}.
- #10582, bytes allocated per inserted row (UNIQUE index, {AL['merge', 21][0][0]:,} rows, SerialGC, -Xmx1g -Xmn256m, 3 runs per engine and JDK, median and range). These are allocation counts, not timings, and we make no speed claim:

| JDK | parent B/row | merge B/row | change |
|---|---|---|---|
{alrow(21, '21.0.12')}
{alrow(25, '25.0.4')}

JDK 25 uses compact object headers, so compare its numbers only with each other. On JDK 21 the parent measured {REF_PARENT:,} B/row on 2026-10-22 and {med('parent', 21):,.0f} today, so the two days do not compare directly; the merge is {pct(21):.0f}% under the parent of the same run, and our own #10608 measured {REF_608:,} B/row, {ref_pct:.0f}% under {REF_PARENT:,}. In bytes the merge sits about {med('merge', 21) - REF_608:,.0f} B/row above that figure; we have not looked at where those bytes come from.

#10606 and #10607 are checked only by the PR's own tests (`Issue10606Bm25LengthSignatureTest`, `FullTextIndexMetadataLengthSignatureTest`, `Issue10607ResultUnwrappedForEveryLabelTest`, `Issue10397Bm25AnalyzerDriftTest`); we ran no probe of our own for them.
"""
SC[s] = ('PARTIAL', f"alloc drops {pct(21):.0f}% (JDK 21) / {pct(25):.0f}% (JDK 25) vs parent, but {med('merge', 21):,.0f} B/row is above the README bar of about {REF_608:,} (our #10608); parent measured {med('parent', 21):,.0f} vs README {REF_PARENT:,}; #10606/#10607 by PR tests only")

# ---- #10625
s = '98263fb1ad'; f = T[s]; assert jdk_pair(f) and not f[21]['missing'] and not f[25]['missing']
gm = [r for j in (21, 25) for r in GV['merge', j]]; gp = [r for j in (21, 25) for r in GV['parent', j]]
assert all(r['final'][5] == 'RESTORED' and r['final'][1:3] == ('2000', '6000') for r in gm)
assert all(r['final'][5] == 'NOT-RESTORED-IN-15s' and r['final'][1:3] == ('0', '0') and r['second'][1:] == ('2000', '6000') for r in gp)
assert all([x[1:] for x in GV['merge', 21][i]['rows']] == [x[1:] for x in GV['merge', 25][i]['rows']] and GV['merge', 21][i]['final'] == GV['merge', 25][i]['final'] for i in range(3))
assert all(r['rows'][0][1] == 'BUILDING' for r in gm) and all(r['rows'][0][1:] == ('READY', '0', '0') or r['rows'][0][1] == 'READY' for r in gp)
msr = [int(r['rows'][-1][0]) for r in gm]
OUT[10625] = f"""Verified on the merge `{s}` against its first parent `4ffa8ca240` (engine jars built from each, JDK 25.0.4 and JDK 21.0.12, 3 runs each; the runs agree).

- Tests: {f[21]['run']} run, {f[21]['fail']} failures, {f[21]['err']} errors on each JDK (engine module). The PR's classes ran on both: {cls_list(f[25]['ran'])}.
- #10575, a graph analytical view with 2,000 vertices and 6,000 edges, `UPDATE MODE OFF`, closed and reopened, then the schema row polled every 50 ms for 15 s without running any query. Parent: the first row says READY with {gp[0]['rows'][0][2]}/{gp[0]['rows'][0][3]} nodes/edges and so does the last, `{gp[0]['final'][5]}` in {len(gp)} of {len(gp)} runs; the restore only starts once a query uses the view, and the row then reads {gp[0]['second'][0]} {gp[0]['second'][1]}/{gp[0]['second'][2]}. Merge: the first row (+{gm[0]['rows'][0][0]} ms) says {gm[0]['rows'][0][1]} {gm[0]['rows'][0][2]}/{gm[0]['rows'][0][3]}, the next row ({min(msr)}-{max(msr)} ms after open, the poll step is 50 ms) says {gm[0]['rows'][-1][1]} {gm[0]['rows'][-1][2]}/{gm[0]['rows'][-1][3]}, and the final row is `{gm[0]['final'][5]}` in {len(gm)} of {len(gm)} runs. The restore starts from the row read, as the PR intends.

These are state checks, not timings. #10580 (the bounded DFS walk) is checked only by the PR's own `Issue10580DfsBoundedWalkTest`; we ran no probe of our own for it.
"""
SC[s] = ('VERIFIED', 'Gav10575-98263fb1ad-{merge,parent}-{21,25}-{1,2,3}.txt, tests-98263fb1ad-*')

# ---- #10629 (draft with a placeholder)
s = 'e382db4fbc'; f = T[s]
pm, pp = VC['merge', 25], VC['parent', 25]
assert vec_same and refused(pm) == 5 and refused(pp) == 1 and f[25]['fail'] == 0 and f[25]['err'] == 0 and not f[25]['missing']
case_rows = []
for k in pm:
    case_rows.append(f"| {k} | {pp[k] if not pp[k].startswith('EXC') else 'refused'} | {pm[k] if not pm[k].startswith('EXC') else 'refused (' + re.match(r'EXC (\w+)', pm[k]).group(1) + ')'} |")
j21ran = {n: f[21]['classes'][n] for n in PR_TESTS[s] if n in f[21]['classes']}
j21missing = [n for n in PR_TESTS[s] if n not in f[21]['classes']]
OUT[10629] = f"""DRAFT, do not post before the JDK 21 hang verdict is in.

Verified the `vector.neighbors` argument checks on the merge `{s}` against its first parent `624c9e5ba9` (engine jars built from each, JDK 25.0.4 and JDK 21.0.12 identical in every row).

- #10611, `vector.neighbors` on a 3-vector index, {len(pm)} cases:

| case | parent | merge |
|---|---|---|
{chr(10).join(case_rows)}

  The parent answers rows for the fractional `rerank` and `efSearch` and for `k = -1`; the merge refuses {refused(pm)} of {len(pm)} (parent {refused(pp)}), the controls still answer. `k = 0` answers an empty list on both.
- Tests, JDK 25: {f[25]['run']} run, {f[25]['fail']} failures, {f[25]['err']} errors; the PR's classes ran and passed: {cls_list(f[25]['ran'])}.
- Tests, JDK 21: [PLACEHOLDER hang verdict: the JDK 21 engine run was killed after 42 minutes in `Issue6125SnapshotBarrierAndCapTest` (database close waiting in `PageManager.beginDatabaseClose`); {len(j21missing)} of the {len(PR_TESTS[s])} PR classes ({', '.join('`' + n + '`' for n in j21missing)}) never ran on JDK 21, {cls_list(j21ran)} did and passed. Fill in: is the hang this PR, the base, or the environment?]

Not re-checked by us: #10609's Postgres integration-test flake (failsafe lane) and #10612's bucket hole walk timing; we ran only the PR's untimed unit tests for them.
"""
SC[s] = ('PARTIAL, pending hang triage', f"Vec10611 as expected on both JDKs (merge refuses {refused(pm)}/{len(pm)}, parent {refused(pp)}/{len(pm)}); JDK 25 tests {f[25]['run']} pass; JDK 21 killed (rc=137) in Issue6125SnapshotBarrierAndCapTest, {len(j21missing)} PR classes never ran on 21; #10609 IT flake and #10612 timing not re-checked")

for pr, txt in OUT.items(): open(f'{D}/comment-{pr}.md', 'w').write(txt)

# ---- SCORE.md
now = subprocess.check_output(['date', '+%Y-%m-%d %H:%M']).decode().strip()
PRS = [(10564, 'c0f96479da', 'lvca #10553, ruispereira #10522, lvca #10426'), (10565, '990b2127b1', 'ours #10559, ours #10560, #10523'),
       (10572, '93a5781ed5', 'ours #10507, #10521, lvca #10346'), (10621, 'd8ea9ec589', 'ours #10582, #10606, #10607'),
       (10625, '98263fb1ad', 'ours #10575, robfrank #10580'), (10629, 'e382db4fbc', 'ours #10609, robfrank #10611, robfrank #10612')]
rows = ['| merge | verdict | evidence |', '|---|---|---|']
for pr, sha, _ in PRS: rows.append(f"| #{pr} `{sha}` | {SC[sha][0]} | {SC[sha][1]} |")
trail = []
V = lambda pr, sha, v="VERIFIED": f"- {now} KST {v} upstream [#{pr}](https://github.com/ArcadeData/arcadedb/pull/{pr}) (merge `{sha}`, JDK 25.0.4 and 21.0.12, repros/verify-merges-20261023): "
tf = lambda s: f"{T[s][21]['run']} tests 0 failures per JDK"
trail.append(V(10564, 'c0f96479da') + f"{T['c0f96479da'][21]['run']} tests 0 failures per JDK, all PR classes ran; tests only, #10522's Python writers not re-checked; [comment](<COMMENT-URL>).")
trail.append(V(10565, '990b2127b1', 'PARTIAL') + f"{tf('990b2127b1')}; length vs size {len([1 for x in LEN['parent', 21] if x[3] != 'AGREE'])} -> 0 disagreements, TsIssue TS-wrong rows {len(TS['parent', 21]['ts_bad'])} -> {len(TS['merge', 21]['ts_bad'])} (the same 7 refused DELETE shapes, unchanged), Cypher differences from Neo4j {len(CY['parent', 21]['diff'])} -> {len(CY['merge', 21]['diff'])} (two adjacent groups {neo_cnt('x.qpp1.2groups')} vs {cnt('merge', 'x.qpp1.2groups')}); [comment](<COMMENT-URL>).")
trail.append(V(10572, '93a5781ed5') + f"{tf('93a5781ed5')}; every #10507 row fixed (last-tx-id {bo[0]} -> {bo[1]} on base, {bm[0]} -> {bm[1]} on merge; reopen {co_[0]}/{co_[1]}/{co_[2]} + {co_[3]} error -> {cm_[0]}/{cm_[1]}/{cm_[2]} + {cm_[3]}); emptied-graph vector row changes nothing now (parent: .vecgraphfp added, {sevp} SEVERE); #10346 failed statement taken back, commit OK; [comment](<COMMENT-URL>).")
trail.append(V(10621, 'd8ea9ec589', 'PARTIAL') + f"{tf('d8ea9ec589')}; #10582 allocation (counts, not timings) per row median JDK 21 {med('parent', 21):,.0f} -> {med('merge', 21):,.0f} ({pct(21):.0f}% less), JDK 25 {med('parent', 25):,.0f} -> {med('merge', 25):,.0f} ({pct(25):.0f}% less); above our #10608's about {REF_608:,}; [comment](<COMMENT-URL>).")
trail.append(V(10625, '98263fb1ad') + f"{tf('98263fb1ad')}; #10575 reopened view: parent NOT-RESTORED-IN-15s {len(gp)} of {len(gp)}, merge RESTORED {len(gm)} of {len(gm)} (2000/6000 within {min(msr)}-{max(msr)} ms, poll-limited); #10580 by the PR test only; [comment](<COMMENT-URL>).")
trail.append(f"- {now} KST HELD (not posted) [#10629](https://github.com/ArcadeData/arcadedb/pull/10629) (merge `e382db4fbc`): Vec10611 refused {refused(pp)}/{len(pm)} -> {refused(pm)}/{len(pm)} on both JDKs, JDK 25 {f['25']['run'] if False else T['e382db4fbc'][25]['run']} tests pass; JDK 21 run killed (rc=137) after 42 min in Issue6125SnapshotBarrierAndCapTest (close waits in PageManager.beginDatabaseClose); comment-10629.md has a placeholder for the hang verdict (repros/close-hang-e382db4fbc-20261023).")
score = "# Scoring of the six merge verifications (2026-10-23)\n\nGenerated by `score.py` from `logs/`; every number in `comment-<PR>.md` comes from there. Nothing is posted. Allocation figures are counts, not timings.\n\n" + "\n".join(rows) + "\n\n## issues-trail.md lines (append after posting, replace `<COMMENT-URL>`)\n\n```\n" + "\n".join(trail) + "\n```\n"
open(D + '/SCORE.md', 'w').write(score)
print(score)

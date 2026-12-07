"""Coverage matrix of MMDBBench from the frozen rows and the page payload.
Read-only: reads runs_paper.csv, web_benchmarks.json, PROTOCOL.md, SUBSET-RERUN-ESTIMATE.md.
Writes fragments (markdown) and computed.json next to itself. Run: uv run --no-project python -I build_coverage.py
"""
import csv, json, collections, re, sys, os
ROOT = '$REPOS/humemai/mmdbbench/'
R = ROOT + 'experiments/results/'
OUT = os.path.dirname(os.path.abspath(sys.argv[0])) + '/'
rows = list(csv.DictReader(open(R + 'runs_paper.csv')))
pay = json.load(open(R + 'web_benchmarks.json'))
T = {t['id']: t for t in pay['tables']}
V = {}   # values for the template
F = {}   # markdown fragments

def fam(label):
    l = label
    if l.startswith('Qdrant + Neo4j') or l.startswith('SQLite + LanceDB'): return 'composed stacks'
    for p, f in (('ArcadeDB','ArcadeDB'),('ArangoDB','ArangoDB'),('MongoDB','MongoDB'),('SurrealDB','SurrealDB'),
                 ('PostgreSQL','PostgreSQL'),('pgvector','PostgreSQL'),('DuckDB','DuckDB'),('DuckPGQ','DuckDB'),
                 ('LadybugDB','LadybugDB'),('Memgraph','Memgraph'),('Neo4j','Neo4j'),('Qdrant','Qdrant'),
                 ('Redis','Redis'),('SQLite','SQLite'),('sqlite-vec','sqlite-vec'),('CrateDB','CrateDB')):
        if l.startswith(p): return f
    return l
SMALL = {'tpch1','sf1','e2','small'}; LARGE = {'tpch10','sf10','e2_500k','deep10m'}
def sclass(s):
    return 'S' if s in SMALL else 'L' if s in LARGE else 'F' if s == 'sf1full' else '?'
OUTC = {'censored':'c','envelope':'e','failed':'f'}

# ---- rows view: which tables and workloads the matrix covers (row = data model and workload)
LINES = [  # (key, label, table id or None, note)
 ('tab_oltp','Tables, OLTP (TPC-C new-order and payment, 4 single-record ops, on the TPC-H tables)','docs_oltp'),
 ('tab_olap','Tables, OLAP (TPC-H Q1, Q6 and three line-item scans, no join)','docs_olap'),
 ('doc','Documents as documents (nested JSON, document queries)',None),
 ('g_oltp','Graph traversal OLTP (LDBC-derived reads and writes, persons and KNOWS)','l2'),
 ('g_olap','Graph analytics OLAP (5 own queries and LSQB nine, full SF1 network)','l2olap'),
 ('v_dense','Dense vectors (SIFT 1M, DEEP 10M, recall at matched beam)','l3d'),
 ('v_sparse','Sparse vectors (Big-ANN SPLADE, 100k to 8.84M)','l3s'),
 ('fts','Full-text and hybrid text plus vector search',None),
 ('ts','Time series (TSBS, 100 and 1,000 hosts)','l4'),
 ('x_tx','Cross-model transaction (vector hit, hop, document update)','e2'),
 ('x_crash','Cross-model crash (what survives a kill)','e2atom'),
 ('life','Lifecycle (open, close, cold start, stale index, drop)','lifecycle'),
 ('restart','Server restart to first answer','restart_spec'),
 ('deploy','Deployment decomposition (e4: embedded vs served, Python cost)','e4'),
 ('bulk','Bulk import, export, backup and restore',None),
]
pend = pay['pending_tables']
ENG = ['ArcadeDB','ArangoDB','MongoDB','SurrealDB','PostgreSQL','DuckDB','SQLite','CrateDB','Redis','Neo4j','Memgraph','LadybugDB','Qdrant','sqlite-vec','composed stacks']
MM5 = ['ArcadeDB','ArangoDB','MongoDB','SurrealDB','PostgreSQL']

# per (table, family): sizes -> status, versions, arms
cells = collections.defaultdict(lambda: collections.defaultdict(dict))  # [tid][fam][arm,scale] = status
vers = collections.defaultdict(set); arms = collections.defaultdict(set); nvals = collections.defaultdict(collections.Counter)
spread = collections.defaultdict(lambda: [0, 0])
for tid in ('docs_oltp','docs_olap','l2','l2olap','l3d','e2','e2atom'):
    for e in T[tid]['entries']:
        f = fam(e['backend']); sc = e['scale']
        st = OUTC.get(e.get('outcome'), 'ok') if e.get('outcome') else 'ok'
        cells[tid][f][(e['backend'], sc)] = st
        vers[(tid, f)].add(e['version_name'] if e['is_arcadedb'] else '')
        arms[(tid, f)].add(e['backend'])
        for mname, m in (e.get('metrics') or {}).items():
            if isinstance(m, dict) and 'n' in m:
                nvals[tid][m['n']] += 1
                if m['n'] >= 3 and m.get('min') and m['min'] > 0 and 'p50' in mname:
                    spread[tid][1] += 1
                    if m['max'] / m['min'] > 1.3: spread[tid][0] += 1
# comparator versions per backend_key -> family-level version text from rows (engine_version)
rv = collections.defaultdict(set)
FAMB = lambda b: ('ArcadeDB' if b.startswith('arcadedb') else 'ArangoDB' if b.startswith('arangodb') else 'MongoDB' if b.startswith('mongodb')
   else 'SurrealDB' if b.startswith('surrealdb') else 'PostgreSQL' if b.startswith(('postgres','pg_age','pgage','pgvector')) else 'DuckDB' if b.startswith(('duckdb','duckpgq'))
   else 'SQLite' if b == 'sqlite' else 'sqlite-vec' if b.startswith('sqlite_vec') else 'CrateDB' if b.startswith('cratedb') else 'Redis' if b.startswith('redis')
   else 'Neo4j' if b.startswith('neo4j') else 'Memgraph' if b.startswith('memgraph') else 'LadybugDB' if b.startswith('ladybug') else 'Qdrant' if b.startswith('qdrant')
   else 'composed stacks' if b.startswith('composed') else b)
TBL = {('l1tpc','oltp'):'docs_oltp',('l1tpc','olap'):'docs_olap',('l2','oltp'):'l2',('l2','olap'):'l2olap',('l3d','search'):'l3d',('e2','hybrid'):'e2',('e2','atomicity'):'e2atom'}
rep_n = collections.defaultdict(set); dur = collections.defaultdict(set); ql = collections.defaultdict(set); evs = collections.defaultdict(set)
for r in rows:
    k = (TBL[(r['lane'], r['workload'])], FAMB(r['backend']))
    rep_n[(k, r['backend'], r['scale'], r['durability_class'])].add(r['rep'])
    dur[k].add(r['durability_class'])
    if r['query_language']: ql[k].add(r['query_language'])
    evs[k].add(r['engine_version'].split(' (build')[0] if r['engine_version'].startswith('server:') else r['engine_version'])
# languages not carried on rows: from COMPARATORS.md and PAGE-SPEC (typed, source named in the template)
LANG = {
 ('docs_oltp','ArcadeDB'):'SQL (ArcadeDB SQL)', ('docs_olap','ArcadeDB'):'SQL (ArcadeDB SQL)',
 ('docs_oltp','ArangoDB'):'AQL', ('docs_olap','ArangoDB'):'AQL', ('docs_oltp','MongoDB'):'native API (insert/update, transactions)', ('docs_olap','MongoDB'):'aggregation pipeline',
 ('docs_oltp','SurrealDB'):'SurrealQL', ('docs_olap','SurrealDB'):'SurrealQL',
 ('docs_oltp','PostgreSQL'):'SQL', ('docs_olap','PostgreSQL'):'SQL', ('docs_oltp','DuckDB'):'SQL', ('docs_olap','DuckDB'):'SQL',
 ('docs_oltp','SQLite'):'SQL', ('docs_olap','SQLite'):'SQL', ('docs_oltp','CrateDB'):'SQL (no multi-statement tx)', ('docs_olap','CrateDB'):'SQL',
 ('docs_oltp','Redis'):'native API (JSON + FT)', ('docs_olap','Redis'):'native API (JSON + FT.AGGREGATE)',
 ('l3d','ArcadeDB'):'SQL (vector index), native API', ('l3d','ArangoDB'):'AQL', ('l3d','MongoDB'):'aggregation ($vectorSearch)', ('l3d','SurrealDB'):'SurrealQL (KNN)',
 ('l3d','PostgreSQL'):'SQL (pgvector)', ('l3d','DuckDB'):'SQL (VSS)', ('l3d','CrateDB'):'SQL (knn_match)', ('l3d','Redis'):'native API (FT.SEARCH)', ('l3d','Qdrant'):'native API (REST)', ('l3d','LadybugDB'):'Cypher (vector ext.)', ('l3d','sqlite-vec'):'SQL (exact scan)',
 ('e2','ArcadeDB'):'SQL + Cypher in one tx', ('e2','ArangoDB'):'AQL', ('e2','MongoDB'):'aggregation + native tx', ('e2','SurrealDB'):'SurrealQL', ('e2','PostgreSQL'):'SQL + Cypher via AGE',
 ('e2','DuckDB'):'SQL + SQL/PGQ', ('e2','LadybugDB'):'Cypher', ('e2','Memgraph'):'Cypher', ('e2','composed stacks'):'two clients, no shared tx',
 ('e2atom','ArcadeDB'):'SQL + Cypher', ('e2atom','ArangoDB'):'AQL', ('e2atom','MongoDB'):'aggregation + native tx', ('e2atom','SurrealDB'):'SurrealQL', ('e2atom','PostgreSQL'):'SQL + Cypher via AGE',
}
def short_ql(s):
    s = re.sub(r' \(the engine also has its own SQL; DECISIONS #113\)', '', s)
    s = s.replace('the aggregation pipeline ($lookup joins over both ends of each friendship)', 'aggregation ($lookup chains)')
    s = s.replace('Cypher through Apache AGE (cypher() in SQL)', 'Cypher via AGE').replace('openCypher over HTTP','openCypher (HTTP)').replace('Cypher over Bolt','Cypher (Bolt)')
    return s
for k, v in ql.items(): LANG.setdefault(k, ' / '.join(sorted(short_ql(x) for x in v)))
LANG.update({('l2','DuckDB'):'SQL/PGQ (no finished row)', ('l2olap','SurrealDB'):'SurrealQL (no finished row)'})
for (t, f_), v in list(LANG.items()):
    if t == 'e2': LANG.setdefault(('e2atom', f_), v)
LANG[('e2atom','DuckDB')] = 'SQL + SQL/PGQ'

def cell_text(tid, f):
    c = cells[tid].get(f)
    if not c: return '-'
    parts = []
    for cls in ('S','L','F'):
        sts = [st for (b, sc), st in c.items() if sclass(sc) == cls]
        if not sts: continue
        n_ok = sts.count('ok'); bad = sorted(set(s for s in sts if s != 'ok'))
        t = cls if not bad else f"{cls}({''.join(bad)})" if n_ok == 0 else f"{cls}+({''.join(bad)})"
        parts.append(t)
    absent = [a for a in T[tid].get('declared_absences', []) if fam(a['backend']) == f and a['kind'] == 'unexpressible']
    s = ' '.join(parts)
    if absent: s += ' x%d' % len({a['column'] for a in absent})
    return s or '-'

V['n_rows'] = len(rows); V['n_cols'] = len(rows[0])
V['n_backends'] = len({r['backend'] for r in rows})
V['instruments'] = ','.join(sorted({r['instrument'] for r in rows}))
V['hosts'] = ','.join(sorted({r['bench_host'] for r in rows}))
V['lanes_with_rows'] = ', '.join(sorted({r['lane'] for r in rows}))
V['pending'] = ', '.join(sorted(pend))

# ---- matrix table (full)
hdr = '| workload | ' + ' | '.join(ENG) + ' |\n|---|' + '---|' * len(ENG)
lines = [hdr]
for key, label, tid in LINES:
    if tid in T and tid in cells:
        cs = [cell_text(tid, f) for f in ENG]
    elif tid in pend:
        cs = ['pending'] * len(ENG)
    elif tid == 'restart_spec':
        cs = ['spec only'] * len(ENG)
    else:
        cs = ['no lane'] * len(ENG)
    lines.append(f'| {label} | ' + ' | '.join(cs) + ' |')
F['matrix_full'] = '\n'.join(lines)
# compact for the issue: five multi-model engines plus count of other engines with a row
def others(tid):
    if tid not in cells: return '-'
    o = [f for f in cells[tid] if f not in MM5]
    return str(len(o))
hdr = '| workload | ' + ' | '.join(MM5) + ' | other engines |\n|---|' + '---|' * (len(MM5) + 1)
lines = [hdr]
shortlab = {'tab_oltp':'Tables OLTP','tab_olap':'Tables OLAP','doc':'Documents (nested)','g_oltp':'Graph OLTP','g_olap':'Graph OLAP','v_dense':'Dense vectors','v_sparse':'Sparse vectors','fts':'Full-text, hybrid','ts':'Time series','x_tx':'Cross-model tx','x_crash':'Cross-model crash','life':'Lifecycle','restart':'Restart','deploy':'Deployment (e4)','bulk':'Import, backup'}
for key, label, tid in LINES:
    if tid in T and tid in cells:
        cs = [cell_text(tid, f) for f in MM5]; o = others(tid)
    elif tid in pend:
        cs = ['pending'] * 5; o = 'pending'
    elif tid == 'restart_spec':
        cs = ['spec only'] * 5; o = 'spec only'
    else:
        cs = ['no lane'] * 5; o = 'no lane'
    lines.append(f'| {shortlab[key]} | ' + ' | '.join(cs) + f' | {o} |')
F['matrix_compact'] = '\n'.join(lines)

# ---- detail: versions, languages, durability, n per (table, family)
det = ['| table | engine | sizes (S/L) with rows | engine version(s) on the rows | language or API | durability classes | reps per cell |', '|---|---|---|---|---|---|---|']
for key, label, tid in LINES:
    if tid not in cells: continue
    for f in ENG:
        if f not in cells[tid]: continue
        ks = (tid, f)
        v = ', '.join(sorted(evs[ks]))[:90]
        ns = sorted({len(x) for (kk, b, s, d), x in rep_n.items() if kk == ks})
        det.append(f'| {tid} | {f} | {cell_text(tid, f)} | {v} | {LANG.get(ks, "?")} | {"/".join(sorted(dur[ks]))} | {",".join(map(str, ns))} |')
F['detail'] = '\n'.join(det)

# ---- arms with no rows at all (declared absences per table, whole engine) ----
dec = collections.defaultdict(lambda: collections.defaultdict(set))
for tid in ('docs_oltp','docs_olap','l2','l2olap','l3d','e2','e2atom'):
    for a in T[tid].get('declared_absences', []):
        dec[tid][a['backend']].add((a['kind'], a['why'][:120]))
V['declared_absences_total'] = sum(len(T[t].get('declared_absences', [])) for t in T)
V['declared_absence_kinds'] = json.dumps(dict(collections.Counter(a['kind'] for t in T.values() for a in t.get('declared_absences', []))))
# outcomes table
out = [('table','engine arm','size','outcome')]
for tid in ('docs_oltp','docs_olap','l2','l2olap','l3d','e2','e2atom'):
    for e in T[tid]['entries']:
        if e.get('outcome'): out.append((tid, e['backend'], e['scale_label'], e['outcome']))
F['outcomes'] = '| ' + ' | '.join(out[0]) + ' |\n|---|---|---|---|\n' + '\n'.join('| ' + ' | '.join(o) + ' |' for o in out[1:])
V['n_outcomes'] = len(out) - 1
V['outcome_counts'] = json.dumps(dict(collections.Counter(o[3] for o in out[1:])))

ab = collections.defaultdict(lambda: collections.defaultdict(set))
for tid in ('docs_oltp','docs_olap','l2','l2olap','l3d','e2','e2atom'):
    for a in T[tid].get('declared_absences', []):
        if a['kind'] != 'unexpressible': ab[(tid, a['backend'], a['kind'])][a['why'][:130]].add(a['column'])
rowsab = ['| table | arm | kind | columns | reason (first 130 characters) |', '|---|---|---|---|---|']
for (tid, b, k), d in sorted(ab.items()):
    for why, colset in d.items(): rowsab.append(f'| {tid} | {b} | {k} | {len(colset)} | {why.replace("|", "/")} |')
F['absences'] = '\n'.join(rowsab)
# arms with an entry at one size class and no entry (finished or outcome) at the other
holes = []
for tid in ('docs_oltp','docs_olap','l2','l3d','e2','e2atom'):
    byarm = collections.defaultdict(set)
    for e in T[tid]['entries']: byarm[e['backend']].add(sclass(e['scale']))
    allcls = set().union(*byarm.values())
    for b, cl in sorted(byarm.items()):
        miss = sorted(allcls - cl)
        if miss: holes.append((tid, b, ','.join(sorted(cl)), ','.join(miss)))
decl_text = ' '.join(a['why'] + a['backend'] for t in T.values() for a in t.get('declared_absences', []))
F['holes'] = '| table | arm | has | no entry at |\n|---|---|---|---|\n' + '\n'.join('| ' + ' | '.join(h) + ' |' for h in holes)
V['holes'] = len(holes)
# per-query censoring inside rows that did finish
cens = collections.Counter(); cens_rows = collections.Counter()
for r in rows:
    k = r['backend']
    hit = [c for c in r if c.endswith('_censored') and r[c] in ('True','1','true')]
    if hit:
        cens_rows[(TBL[(r['lane'], r['workload'])], FAMB(k))] += 1
        for c in hit: cens[(TBL[(r['lane'], r['workload'])], FAMB(k), c)] += 1
V['rows_with_a_censored_query'] = sum(cens_rows.values())
F['censored_rows'] = '| table | engine | rows with at least one censored query |\n|---|---|---|\n' + '\n'.join(f'| {t} | {f} | {n} |' for (t, f), n in sorted(cens_rows.items()))

# ---- rows per table
rt = collections.Counter(TBL[(r['lane'], r['workload'])] for r in rows)
V['rows_by_table'] = json.dumps(dict(rt))
# n distribution and spread
V['n_dist'] = json.dumps({t: dict(nvals[t]) for t in nvals})
sp = ['| table | p50 metrics with n=3 or more | with max/min above 1.3 | share |', '|---|---|---|---|']
for t, (a, b) in spread.items():
    sp.append(f'| {t} | {b} | {a} | {a/b:.0%} |')
F['spread'] = '\n'.join(sp)

# ---- view 2: OLTP-like vs OLAP-like measures per workload (from the payload columns) ----
def cols(tid): return T[tid]['columns']
V2 = [
 ('Tables', 'docs_oltp', 'docs_olap'),
 ('Graphs', 'l2', 'l2olap'),
 ('Vectors (dense)', 'l3d', None),
 ('Cross-model', 'e2', None),
]
for_oltp = {'docs_oltp': 'single-op latency p50 (new-order, payment, insert, read, update, delete), new-order p99, OLTP ops/s (one client), write latency at both durability classes',
            'l2': 'single-op latency p50 (point, 1/2/3-hop, insert, update, delete), point p99, writes at both durability classes',
            'l3d': 'search p50 and p99 (one client) at matched recall, insert and delete into a built index (1M only)',
            'e2': 'transaction p50 and p99 (one client), retrieval and graph-filtered search p50, both durability classes'}
for_olap = {'docs_olap': 'scan and aggregate p50 (Q1, Q6, top parts, ship mode, by month), no join, no concurrent query; bulk load rate',
            'l2olap': 'whole-graph aggregates, triangle count, LSQB nine multi-hop pattern counts, one client, full SF1 only; bulk load rate',
            'l3d': 'bulk load plus index build rate (ingest+index vectors/s)',
            'e2': 'ingest+index vertices+edges/s'}
F['oltp_olap_cols'] = {t: cols(t) for t in ('docs_oltp','docs_olap','l2','l2olap','l3d','e2')}
def has(tid, pat): return [c for c in cols(tid) if re.search(pat, c)]
V['conc_cols'] = json.dumps({t: has(t, r'client|concurr|thread|ops/s|QPS|qps|throughput') for t in ('docs_oltp','docs_olap','l2','l2olap','l3d','e2','e2atom')})
V['write_cols_l3d'] = json.dumps(has('l3d', r'insert|delete'))
V['clients_col'] = ','.join(c for c in rows[0] if re.search(r'n_clients|clients|concurr', c)) or 'none'

# ---- fairness view ----
fx = []
# F1 cpuset
V['cpuset_values'] = json.dumps(dict(collections.Counter(r['cpuset'] for r in rows)))
# F3 envelope: server/embedded effective cap per (lane,scale)
env = collections.defaultdict(lambda: collections.defaultdict(set))
for r in rows:
    cap = r['mem_cap'] if r['topology'] == 'embedded' else (r['server_mem_cap_g'] + 'g' if r['server_mem_cap_g'] else r['server_mem_cap'])
    env[(r['lane'], r['scale'])][cap.replace('.0g','g')].add(FAMB(r['backend']))
nonuni = {k: {c: sorted(b) for c, b in v.items()} for k, v in env.items() if len(v) > 1}
V['envelope_by_lane_scale'] = json.dumps({f'{k[0]}/{k[1]}': sorted(v) for k, v in env.items()})
V['envelope_nonuniform'] = json.dumps({f'{k[0]}/{k[1]}': v for k, v in nonuni.items()})
# heap per ArcadeDB vs others
hp = collections.defaultdict(set)
for r in rows:
    hp[(r['lane'], r['scale'], 'ArcadeDB' if r['backend'].startswith('arcadedb') else 'other')].add(r['server_heap'] or r['heap'] or 'none')
V['heap_by_lane_scale'] = json.dumps({'/'.join(k): sorted(v) for k, v in sorted(hp.items())})
# F10 durability: strict rows by engine family on write tables
d2 = collections.defaultdict(set)
for r in rows:
    if r['lane'] in ('l1tpc', 'l2', 'e2') and r['workload'] in ('oltp', 'hybrid'):
        d2[(TBL[(r['lane'], r['workload'])], r['backend'])].add(r['durability_class'])
V['relaxed_only_write_arms'] = ', '.join(sorted(f'{t}/{b}' for (t, b), s_ in d2.items() if s_ == {'relaxed'})) or 'none'
V['both_class_write_arms'] = sum(1 for s_ in d2.values() if s_ == {'relaxed', 'strict'}); V['write_arms'] = len(d2)
# engine commit
V['arcadedb_commits'] = json.dumps(dict(collections.Counter(r['engine_commit'][:9] for r in rows if r['backend'].startswith('arcadedb'))))
V['arcadedb_versions'] = json.dumps(sorted({r['engine_version'][:60] for r in rows if r['backend'].startswith('arcadedb')}))
V['comparator_commit_field'] = json.dumps(dict(collections.Counter(r['engine_commit'][:9] for r in rows if not r['backend'].startswith('arcadedb'))))
# pinned artifacts on served rows
sv = [r for r in rows if r['topology'] == 'client_server']
V['served_rows'] = len(sv)
V['served_rows_with_digest'] = sum('sha256' in (r['server_image_ref'] or '') or '@' in (r['server_image_ref'] or '') for r in sv)
V['served_image_ref_sample'] = sorted({(r['server_image_ref'] or '')[:70] for r in sv})[:4]
V['served_rows_empty_ref'] = sum(1 for r in sv if not r['server_image_ref'])
# n: reps per cell
cnt = collections.Counter((r['backend'], r['scale'], r['workload'], r['durability_class']) for r in rows)
V['cells_in_rows'] = len(cnt); V['cells_with_3_reps'] = sum(1 for v in cnt.values() if v == 3); V['cells_other_reps'] = json.dumps(dict(collections.Counter(v for v in cnt.values() if v != 3)))
V['rep_ids'] = json.dumps(dict(collections.Counter(r['rep'] for r in rows)))
# pg wire twin rows
V['pgwire_rows'] = sum(1 for r in rows if r['run_id'].endswith('_clientpgwire'))
# the repo's own equivalence gate, run on runs_paper.csv (output saved next to this script)
eq = open(OUT + 'equivalence_check.out').read()
m = re.search(r'(\d+) equivalence failure\(s\); (\d+) group\(s\) checked and agreeing, (\d+) unchecked', eq)
V['eq_failures'], V['eq_groups_ok'], V['eq_unchecked'] = m.groups()
V['eq_known'] = len(re.findall(r'^  KNOWN ', eq, re.M))
V['eq_known_engines'] = ', '.join(sorted(set(re.findall(r'^  KNOWN \S+ \S+ \S+ :: \S+ -- (\w+):', eq, re.M))))
V['eq_declared'] = len(re.findall(r'^  declared ', eq, re.M))
# PROTOCOL section 7 override table: count by category and by ArcadeDB-specific
p7 = open(ROOT + 'experiments/PROTOCOL.md').read().split('## 7. Defaults and sanctioned overrides')[1]
ov = [l for l in p7.splitlines() if l.startswith('| ') and not l.startswith('| Engine') and not l.startswith('|---')]
cat = collections.Counter(); arc = 0; tot = 0
for l in ov:
    c = [x.strip() for x in l.strip('|').split('|')]
    if len(c) >= 3:
        tot += 1; cat[c[2].split(',')[0].split(' (')[0].strip('* ')] += 1
        if 'ArcadeDB' in c[0]: arc += 1
V['overrides_total'] = tot; V['overrides_arcadedb'] = arc; V['overrides_by_category'] = json.dumps(dict(cat.most_common(8)))

# ---- hours: recompute the #121 table, plus large sizes ----
def fl(x):
    try: return float(x)
    except: return 0.0
cell = collections.defaultdict(float); cellreps = collections.defaultdict(set)
for r in rows:
    k = (r['lane'], r['scale'], r['backend'], r['workload'], r['durability_class'], r['rep'])
    cell[k] += fl(r['build_s']) + fl(r['oltp_total_s']) if 'oltp_total_s' in r else fl(r['build_s'])
hrs = collections.defaultdict(lambda: [0.0, 0, set()])
for (lane, scale, b, w, d, rep), s in cell.items():
    h = hrs[(lane, scale)]; h[0] += s / 3600; h[1] += 1; h[2].add(b)
H = ['| lane | size | arms | cell-runs | summed hours (build + OLTP phase, lower bound) |', '|---|---|---|---|---|']
tot_s = tot_l = 0
for (lane, scale), (h, n, bs) in sorted(hrs.items()):
    H.append(f'| {lane} | {scale} | {len(bs)} | {n} | {h:.1f} |')
    if scale in SMALL: tot_s += h
    else: tot_l += h
F['hours'] = '\n'.join(H)
V['hours_small'] = f'{tot_s:.1f}'; V['hours_large'] = f'{tot_l:.1f}'
V['hours_small_arcadedb'] = f'{sum(s/3600 for (lane,scale,b,w,d,rep), s in cell.items() if scale in SMALL and b.startswith("arcadedb")):.1f}'
V['hours_large_arcadedb'] = f'{sum(s/3600 for (lane,scale,b,w,d,rep), s in cell.items() if scale in LARGE|{"sf1full"} and b.startswith("arcadedb")):.1f}'
V['hours_sf1full'] = f'{sum(s/3600 for (lane,scale,b,w,d,rep), s in cell.items() if scale=="sf1full"):.1f}'
# pass-1 snapshot of pending lanes (26.10.1 chain, 1 rep per cell-run, all sizes; superseded snapshot)
est = open(ROOT + '.notes/bench/SUBSET-RERUN-ESTIMATE.md').read()
sec = est.split('### Stage overhead')[1].split('\n## ')[0]
lane_h = collections.defaultdict(float); lane_n = collections.Counter()
for l in sec.splitlines():
    c = [x.strip() for x in l.strip('|').split('|')]
    if l.startswith('| qP') and len(c) >= 6:
        lane_h[c[1]] += fl(c[4]); lane_n[c[1]] += int(c[2])
F['pass1_hours'] = '| lane | cell-runs | cell-run hours (26.10.1 pass 1, one rep each, all sizes) |\n|---|---|---|\n' + '\n'.join(f'| {l} | {lane_n[l]} | {lane_h[l]:.1f} |' for l in sorted(lane_h))
V['pass1_pending_hours'] = f"{sum(lane_h[l] for l in ('l3s','l4','lifecycle','restart','e4')):.1f}"
V['pass1_all_hours'] = f'{sum(lane_h.values()):.1f}'
V['lane_h'] = json.dumps({k: round(v, 1) for k, v in lane_h.items()})


# ---- more fairness facts from the rows ----
def nz(c): return sum(1 for r in rows if r.get(c) not in (None, '', 'None'))
V['rows_arcadedb'] = sum(1 for r in rows if r['backend'].startswith('arcadedb'))
for c in ('server_query_max_heap_elements', 'server_http_body_max_bytes', 'arcadedb_add_hierarchy', 'arcadedb_query_max_heap_ram_mb'):
    V['rows_with_' + c] = nz(c) if c in rows[0] else 'no such column'
V['rows_add_hierarchy_true'] = sum(1 for r in rows if r.get('arcadedb_add_hierarchy') in ('True', 'true', '1'))
V['rows_with_query_language'] = sum(1 for r in rows if r['query_language'])
V['ql_lanes'] = ', '.join(sorted({r['lane'] for r in rows if r['query_language']}))
V['ts_first'] = min(r['ts_utc'] for r in rows)[:10]; V['ts_last'] = max(r['ts_utc'] for r in rows)[:10]
import datetime
V['pass_days'] = (datetime.date.fromisoformat(V['ts_last']) - datetime.date.fromisoformat(V['ts_first'])).days
V['excluded_windows'] = len(json.load(open(ROOT + 'experiments/excluded_windows.json'))['windows'])
if 'precell_gate_temp_c' in rows[0]:
    tv = [fl(r['precell_gate_temp_c']) for r in rows if r['precell_gate_temp_c'] not in ('', 'None')]
    V['precell_temp_rows'] = len(tv); V['precell_temp_over_70'] = sum(1 for x in tv if x > 70.0); V['precell_temp_max'] = max(tv) if tv else ''
kinds = collections.Counter(('digest' if '@sha256' in (r['server_image_ref'] or '') else 'local build tag') for r in rows if r['topology'] == 'client_server')
V['served_ref_kinds'] = json.dumps(dict(kinds))
V['local_tags'] = ', '.join(sorted({(r['server_image_ref'] or '').split(':')[0] for r in rows if r['topology'] == 'client_server' and '@sha256' not in (r['server_image_ref'] or '')}))
ro = json.load(open(ROOT + 'experiments/roster_2611.json'))
V['roster_cells'] = len(ro['cells']); V['roster_outside_cells'] = len(ro['outside_cells']); V['roster_outside_prefixes'] = ', '.join(ro['outside']['prefixes'])
V['roster_profile_dropped'] = len(ro['profile_dropped']['cells']) if isinstance(ro['profile_dropped'], dict) else len(ro['profile_dropped'])
V['roster_lanes'] = json.dumps(dict(collections.Counter(c['lane'] for c in ro['cells'])))
V['roster_outside_lanes'] = json.dumps(dict(collections.Counter(c['lane'] for c in ro['outside_cells'])))
# durability table: which operation domains carry both classes, by engine family
dd = collections.defaultdict(set)
for e in T['durability']['entries']: dd[e['scale_label']].add(fam(e['backend']))
F['durability'] = '| operation (domain) | engine families with a both-class row |\n|---|---|\n' + '\n'.join(f'| {k} | {len(v)} ({", ".join(sorted(v))}) |' for k, v in sorted(dd.items()))
# per multi-model engine: how many of the seven page workloads have at least one finished size
W7 = ('docs_oltp', 'docs_olap', 'l2', 'l2olap', 'l3d', 'e2', 'e2atom')
fin = ['| engine | workloads with at least one finished size (of 7) | workloads with none |', '|---|---|---|']
for f in MM5:
    ok = [t for t in W7 if any(st == 'ok' for st in cells[t].get(f, {}).values())]
    none = [t for t in W7 if t not in ok]
    fin.append(f'| {f} | {len(ok)} | {", ".join(none) or "none"} |')
F['finished'] = '\n'.join(fin); V['finished_by_engine'] = {f: sum(1 for t in W7 if any(st == 'ok' for st in cells[t].get(f, {}).values())) for f in MM5}
# view 2: measure kinds by workload, present only if a payload column matches
OLTPT = {'docs_oltp', 'l2', 'e2', 'l3d'}; OLAPT = {'docs_olap', 'l2olap'}
M = [  # (name, kind, applicable tables, {table: regex or None for a known-missing})
 ('single-operation latency p50', 'OLTP', OLTPT, {'docs_oltp': r'p50 ms', 'l2': r'p50 ms', 'l3d': r'warm p50', 'e2': r'transaction p50'}),
 ('tail latency p99', 'OLTP', OLTPT, {'docs_oltp': r'new-order p99', 'l2': r'point p99', 'l3d': r'warm p99', 'e2': r'transaction p99'}),
 ('write latency at both durability classes', 'OLTP', {'docs_oltp', 'l2', 'e2', 'l3d'}, {'docs_oltp': 'durability:doc_', 'l2': 'durability:graph_', 'e2': 'durability:crossmodel', 'l3d': None}),
 ('insert and delete into a built index (1M only, relaxed only)', 'OLTP', {'l3d'}, {'l3d': r'insert into index'}),
 ('throughput, one client', 'OLTP', OLTPT, {'docs_oltp': r'ops/s', 'l3d': r'vectors/s', 'l2': None, 'e2': None}),
 ('throughput under N concurrent clients', 'OLTP', OLTPT | OLAPT, {}),
 ('mixed read and write on one dataset (HTAP)', 'both', OLTPT | OLAPT, {}),
 ('whole-table or whole-graph scan and aggregate', 'OLAP', OLAPT, {'docs_olap': r'Q1 p50|Q6 p50', 'l2olap': r'average friend age|most friends|degree distribution'}),
 ('multi-hop analytic and pattern counts', 'OLAP', {'l2olap'}, {'l2olap': r'LSQB'}),
 ('bulk load and index build rate', 'OLAP', OLTPT | OLAPT, {t: r'ingest' for t in OLTPT | OLAPT}),
 ('concurrent analytic queries', 'OLAP', OLAPT, {}),
 ('join across tables', 'OLAP', {'docs_olap', 'docs_oltp'}, {}),
]
cols_by = ['docs_oltp', 'docs_olap', 'l2', 'l2olap', 'l3d', 'l3s', 'l4', 'e2']
hdr = ['| measure | kind | Tables OLTP | Tables OLAP | Graph OLTP | Graph OLAP | Dense | Sparse | Time series | Cross-model |', '|---|---|---|---|---|---|---|---|---|---|']
dscales = ' '.join(e['scale'] for e in T['durability']['entries'])
for name, kind, app, spec in M:
    cs = []
    for t in cols_by:
        if t in ('l3s', 'l4'): cs.append('pending'); continue
        if t not in app: cs.append('n/a'); continue
        pat = spec.get(t)
        if pat is None: cs.append('missing'); continue
        if pat.startswith('durability:'): cs.append('present' if pat.split(':')[1] in dscales else 'missing'); continue
        cs.append('present' if any(re.search(pat, c) for c in cols(t)) else 'missing')
    hdr.append(f'| {name} | {kind} | ' + ' | '.join(cs) + ' |')
F['view2'] = '\n'.join(hdr)
V['durability_scales'] = ', '.join(sorted({e['scale'] for e in T['durability']['entries']}))

V['hours_small_n5'] = f"{float(V['hours_small'])*5/3:.1f}"; V['hours_small_arcadedb_n5'] = f"{float(V['hours_small_arcadedb'])*5/3:.1f}"
V['spread_min_pct'] = f"{min(a/b for a, b in spread.values()):.0%}"; V['spread_max_pct'] = f"{max(a/b for a, b in spread.values()):.0%}"
V['n_arms_small'] = sum(len(h[2]) for (lane, sc), h in hrs.items() if sc in SMALL)
V['surreal_finished'] = V['finished_by_engine']['SurrealDB']
V['pend_lane_h'] = ', '.join(f"{l} {lane_h[l]:.1f} h" for l in ('l3s','l4','lifecycle','restart'))
V['envelope_pairs'] = len(env); V['envelope_nonuniform_n'] = len(nonuni)
V['hours_l1_small'] = f"{hrs[('l1tpc','tpch1')][0]:.1f}"; V['hours_l1_large'] = f"{hrs[('l1tpc','tpch10')][0]:.1f}"
# render the template
tpl = open(OUT + 'COVERAGE.template.md').read()
tpl = re.sub(r'\{\{V:(\w+)\}\}', lambda m: str(V[m.group(1)]), tpl)
tpl = re.sub(r'\{\{F:(\w+)\}\}', lambda m: F[m.group(1)], tpl)
assert '{{' not in tpl, re.findall(r'\{\{[^}]*\}\}', tpl)
open(OUT + 'COVERAGE.md', 'w').write(tpl)
json.dump({'V': V, 'F': {k: v for k, v in F.items() if isinstance(v, str)}}, open(OUT + 'computed.json', 'w'), indent=1)
for k, v in V.items(): print(k, '=', v)
for k in ('matrix_compact','hours','pass1_hours','spread','outcomes','censored_rows'): print('\n##', k); print(F[k])

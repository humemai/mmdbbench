import re, json, statistics as st, collections
D = '$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/'
AB = D + 'post3-glue-ab-laptop-20261114/gate2/ab-score.md'
CP = D + 'crud-parity-20261114/cell-paths.md'
STATUS = '$BUILD_SCRATCH/landing-rehearsal-20261114/status/STATUS.copy.txt'
OUT = 'post3rs_report.md'
num = lambda s: float(s.replace(',', ''))

# 1. ab-score savings (us)
ab = {}
for l in open(AB):
    c = [x.strip() for x in l.strip().strip('|').split('|')]
    if len(c) >= 10 and c[0][:2] in ('j_', 'n_') and c[3] not in ('-',):
        ab[c[0]] = dict(pr=c[2], A=float(c[3]), B=float(c[4]), ratio=c[6], verdict=c[9], saving=float(c[3]) - float(c[4]))
# 2. cell-paths section 4 (value, noise) and section 8 (relaxed, strict)
sec4, sec8 = {}, {}
sect = 0
for l in open(CP):
    if l.startswith('## '):
        sect = int(re.match(r'## (\d+)\.', l).group(1)) if re.match(r'## (\d+)\.', l) else -1
    if sect == 4 and l.startswith('| ') and '`' in l:
        c = [x.strip() for x in l.strip().strip('|').split('|')]
        if len(c) < 7: continue
        ms = re.findall(r'`([^`]+)` ([\d.,]+) / ([\d.,]+)', c[3])
        ns = re.findall(r'([\d.]+)% / ([\d.]+)%', c[4])
        for (m, vj, vn), (nj, nn) in zip(ms, ns):
            sec4[(c[0], m)] = dict(vj=num(vj), vn=num(vn), nj=float(nj), nn=float(nn))
    if sect == 8 and l.startswith('| ') and '`' in l:
        c = [x.strip() for x in l.strip().strip('|').split('|')]
        sec8[(c[0], c[1].strip('`'), c[2])] = (float(c[3]), float(c[4]))

S = lambda k: ab[k]['saving']
cands = []  # cell, metric, wheel, path, savekey, bound
for cell in ('l2/oltp/sf1', 'l2/oltp/sf10'):
    for m in ('write_p50_ms', 'update_p50_ms', 'delete_p50_ms'):
        cands.append((cell, m, 'native', 'with db.transaction() + db.command (l2_graph.py:421)', 'n_tx_insert', 'measured-shape'))
for cell in ('l1tpc/oltp/tpch1', 'l1tpc/oltp/tpch10'):
    for m in ('crud_insert_p50_ms', 'crud_update_p50_ms', 'crud_delete_p50_ms', 'neworder_p50_ms', 'payment_p50_ms'):
        cands.append((cell, m, 'native', 'explicit db.begin()/db.commit() (l1_tpc.py:1203-1244)', 'n_tx_empty', 'UPPER BOUND'))
for m in ('mutate_insert_per_op_ms', 'mutate_delete_per_op_ms'):
    cands.append(('l3d/search/small', m, 'native', 'explicit db.begin()/db.commit() (l3d_dense.py:722-736)', 'n_tx_empty', 'UPPER BOUND'))
for cell in ('e2/hybrid/e2', 'e2/hybrid/e2_500k'):
    cands.append((cell, 'hybrid_p50_ms', 'native', 'with db.transaction() + 2 queries + UPDATE (e2_hybrid.py:312)', 'n_tx_insert', 'UPPER BOUND'))
cands.append(('l1tpc/oltp/tpch1', 'crud_read_p50_ms', 'jvm', '1-row db.query().to_list() (l1_tpc.py:1231), #382 to_list', 'j_list_1', 'WEAK-no-claim'))

lines = []
rerun = collections.OrderedDict()
tab = []
for cell, m, wheel, path, key, bound in cands:
    e = sec4[(cell, m)]
    noise = e['nn'] if wheel == 'native' else e['nj']
    pooled = e['vn'] if wheel == 'native' else e['vj']
    k8 = (cell, m, wheel)
    classes = [('relaxed', sec8[k8][0] * 1000, 'sec8 per-class')] if k8 in sec8 else []
    if k8 in sec8: classes.append(('strict', sec8[k8][1] * 1000, 'sec8 per-class'))
    if not classes:
        unit = 1000 if m.endswith('_ms') else 1
        classes = [('pooled', pooled * unit, 'sec4 pooled, per-class not in sec8')]
    for cls, val_us, src in classes:
        sv = S(key); ratio = 100 * sv / val_us
        if wheel == 'jvm': verdict = 'SKIP (no claim: ' + ab[key]['verdict'] + ')'
        elif cls == 'strict': verdict = 'SKIP (commit-bound)'
        elif ratio > noise: verdict = 'RERUN' + (' (if upper bound holds)' if bound == 'UPPER BOUND' else '')
        else: verdict = 'SKIP (below noise)'
        tab.append((cell, m, wheel, cls, path, key, sv, val_us, ratio, noise, verdict, bound, src))
        if verdict.startswith('RERUN'): rerun.setdefault(cell, []).append((m, cls, verdict))

# 3. durations from STATUS (native base chain qN01..qN21)
stage_re = re.compile(r'^\[20\d\d-[^\]]+\] (q[A-Z]+\d+)\b')
run_re = re.compile(r'^\s*\[(\d+)/(\d+)\] (\S+?)_r(\d+)(_dstrict)? ([0-9.]+)s \(([^)]*)\) -> (\S+)')
gate_re = re.compile(r'^\[20\d\d-[^\]]+\] (qN\d+): (\S+?)( strict)? TEMP GATE: start [\d.]+ C, waited (\d+) s, gate_ok=true')
cur = None; runs = collections.defaultdict(list); gates = collections.defaultdict(list)
for line in open(STATUS, errors='replace'):
    m = stage_re.match(line)
    if m: cur = m.group(1)
    g = gate_re.match(line)
    if g: gates[(g.group(2), bool(g.group(3)))].append(int(g.group(4)))
    r = run_re.match(line)
    if r and cur and re.match(r'qN\d\d$', cur) and r.group(8) == 'ok':
        runs[(r.group(3), bool(r.group(5)))].append(float(r.group(6)))
CELLKEY = {'l2/oltp/sf1': ('l2_arcadedb_graph_embedded_oltp_sf1', 'l2/sf1/arcadedb_graph_embedded/oltp'),
           'l2/oltp/sf10': ('l2_arcadedb_graph_embedded_oltp_sf10', 'l2/sf10/arcadedb_graph_embedded/oltp'),
           'l1tpc/oltp/tpch1': ('l1tpc_arcadedb_embedded_oltp_tpch1', 'l1tpc/tpch1/arcadedb_embedded/oltp'),
           'l1tpc/oltp/tpch10': ('l1tpc_arcadedb_embedded_oltp_tpch10', 'l1tpc/tpch10/arcadedb_embedded/oltp'),
           'l3d/search/small': ('l3d_arcadedb_dense_embedded_search_small', 'l3d/small/arcadedb_dense_embedded/search')}
dur = {}
for cell, (rk, gk) in CELLKEY.items():
    rl = runs.get((rk, False), []); sr = runs.get((rk, True), [])
    gr = gates.get((gk, False), [])
    dur[cell] = dict(relaxed=rl, strict=sr, gate=gr)

def hrs(cells, both):
    tot = 0; rows = []
    for c in cells:
        d = dur[c]
        r = st.median(d['relaxed']) if d['relaxed'] else float('nan')
        s = st.median(d['strict']) if d['strict'] else 0.0
        g = st.median(d['gate']) if d['gate'] else 0.0
        per = r + g + ((s + g) if both and d['strict'] else 0)
        rows.append((c, len(d['relaxed']), r, len(d['strict']), s, len(d['gate']), g, per, 3 * per / 3600))
        tot += 3 * per / 3600
    return rows, tot

out = []
P = out.append
P('# post3 rerun set: candidates and mini hours (generated by post3rs_final.py; read-only study, nothing run)\n')
P('Sources: ab-score.md Verdicts (savings = A median minus B median, us), cell-paths.md sections 4 (value, noise pooled over classes, 3-rep range) and 8 (per-class medians), STATUS.copy.txt cell-run lines of the native base chain qN01..qN21.\n')
P('## Savings used (us per operation, laptop, post2 -> post3)\n')
P('| figure | PR | A us | B us | saving us | B/A [CI] | verdict |\n|---|---|---|---|---|---|---|')
for k in ('n_tx_empty', 'n_tx_insert', 'n_update_one', 'j_iter_1', 'j_iter_100', 'j_iter_100k', 'j_list_1', 'j_list_100', 'j_list_100k', 'j_ins_arrow', 'j_ins_dataframe', 'j_ins_columns'):
    a = ab[k]; P(f"| {k} | {a['pr']} | {a['A']:.3f} | {a['B']:.3f} | {a['saving']:.3f} | {a['ratio']} | {a['verdict']} |")
P('\n## Candidate arithmetic (ratio = saving / metric value; noise = relative 3-rep range from cell-paths section 4)\n')
P('| cell | metric | wheel | class | path | saving figure | saving us | metric us | ratio % | noise % | verdict | bound |\n|---|---|---|---|---|---|---|---|---|---|---|---|')
for t in tab:
    P(f"| {t[0]} | {t[1]} | {t[2]} | {t[3]} | {t[4]} | {t[5]} | {t[6]:.3f} | {t[7]:.1f} | {t[8]:.2f} | {t[9]:.1f} | {t[10]} | {t[11]} ({t[12]}) |")
P('\n## Cells with at least one RERUN metric\n')
for c, v in rerun.items(): P(f'- {c}: ' + ', '.join(f'{m} [{cl}] {vd}' for m, cl, vd in v))
for label, cells in (('all cells with a RERUN metric', list(rerun)), ('only cells whose RERUN does not rely on an upper bound', [c for c, v in rerun.items() if any('upper bound' not in vd for _, _, vd in v)])):
    for both in (False, True):
        rows, tot = hrs(cells, both)
        P(f"\n## Hours, 3 reps, {label}, {'relaxed+strict' if both else 'relaxed only'} (median of qN cell-run seconds + median TEMP GATE wait per run; wheel/image prep and the harness checkout: not measured)\n")
        P('| cell | n relaxed | relaxed s | n strict | strict s | n gate | gate s | s per rep | hours x3 |\n|---|---|---|---|---|---|---|---|---|')
        for r in rows: P(f'| {r[0]} | {r[1]} | {r[2]:.1f} | {r[3]} | {r[4]:.1f} | {r[5]} | {r[6]:.0f} | {r[7]:.0f} | {r[8]:.2f} |')
        P(f'| TOTAL | | | | | | | | {tot:.2f} |')
P('\nRaw durations used (s): ' + json.dumps({c: {k: v for k, v in d.items()} for c, d in dur.items()}))
open(OUT, 'w').write('\n'.join(out) + '\n')
print('\n'.join(out)[:9000])

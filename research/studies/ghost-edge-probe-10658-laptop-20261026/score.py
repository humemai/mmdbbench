#!/usr/bin/env python3
"""REMOVE WHEN: the ghost-edge-probe-10658-laptop study is finished (README in this folder).
score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{txt,meta} into one jsonl per figure (workload am|dn x query shape), runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables, the verdict by the README rule),
OUTDIR/ab.txt (every ab.py output, '== <wl> <shape> <pair>' blocks: night_score.sh reads it), OUTDIR/weak.txt (one line per weakness; empty = not weak) and OUTDIR/findings.txt (answers that differ, REF mismatches, FAIL lines: reported, never hidden).
Arms: A = upstream main (probe present), B = the same commit with the probe skipped, Z = A again. In ab.py's input the reference A is labelled A and the compared arm B, so ab.py's ratio is compared / reference:
  B vs A = probe-off over probe-on (< 1 means the probe costs time); Z vs A = the A/A control. The COST of the probe is the interval 1/ratio = A/B: [1/hi, 1/lo].
RULE (README.md, written before any timed run):
  figure = (graph, query shape), 2 x 15 = 30, all gating. Value = mean ms per query of one run (GhostProbe.java: >= 200 queries, warm-up discarded). Valid B-vs-A figure: >= 10 clean pairs (ab.py drops round 0 and flagged pairs) and 95% CI width of the median ratio <= 0.10, no COLLISION.
  Class by the lower end of the cost interval (1/hi): > 1.10 -> 'probe costs > 10%'; > 1.03 (and <= 1.10) -> 'between 3% and 10%'; else 'not measurable' (a CI whose lower cost end is <= 1.03; if the B arm is the slower one by CI, lo > 1.03, the row says REVERSED).
  A/A control per graph (15 figures): every Z-vs-A figure has >= 10 clean pairs; at most 2 of the 15 CIs exclude 1.00 and each of those lies inside [0.97, 1.03]. WEAK (exit 3) when a B-vs-A figure fails its validity, an A/A control fails, there is a COLLISION, or a figure has no data.
Exit 0 and last line 'ok' otherwise."""
import concurrent.futures, glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: tests with synthetic rounds
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WLS = {"am": "agent-memory-like (100k vertices, power-law out-degree, mean 5)", "dn": "dense (30k vertices, out-degree 40)"}
SHAPES = [("hop1", "control: fixed 1 hop, returns rows"), ("hop2", "control: fixed 2 hops, count(DISTINCT b)"), ("vl2", "Cypher [*1..2] count(DISTINCT b)"), ("vl4", "Cypher [*1..4] count(DISTINCT b) (the issue's shape)"),
          ("vl6", "Cypher [*1..6] count(DISTINCT b)"), ("vl4typed", "Cypher [:R*1..4] count(DISTINCT b)"), ("vl4where", "Cypher [*1..4] WHERE b.kind = 'k1' count(DISTINCT b)"), ("vl3rows", "Cypher [*1..3] RETURN DISTINCT b.id (rows)"),
          ("vl3limit", "Cypher [*1..3] RETURN DISTINCT b.id LIMIT 10"), ("vl2both", "Cypher undirected [*1..2] count(DISTINCT b)"), ("pathcount3", "Cypher [*1..3] count(b) (paths)"), ("shortest", "Cypher shortestPath [*..6]"),
          ("sqltraverse", "SQL TRAVERSE out() MAXDEPTH (4 am, 2 dn)"), ("sqlmatch", "SQL MATCH while $depth < (4 am, 2 dn), DISTINCT"), ("sqlshort", "SQL shortestPath()")]
MINPAIRS, MAXW, C3, C10, AA_EXCL, AA_LO, AA_HI = 10, 0.10, 1.03, 1.10, 2, 0.97, 1.03
runs = {}; ans = {}; refs = {}; fails = []; nocheck = 0   # runs[(wl, arm, k)] = (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    for m in re.finditer(r"^FAIL (\S+) (.*)$", t, re.M): fails.append(f"{wl} {arm} round {k}: {m.group(1)} {m.group(2)[:120]}")
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): nocheck += 1; continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\S+) ([0-9.]+) ms ", t, re.M)}, json.load(open(meta)))
    for m in re.finditer(r"^ANSWER (\S+) (-?\d+) rows_per_query ([0-9.]+)", t, re.M): ans.setdefault((m.group(1), arm), set()).add((int(m.group(2)), m.group(3)))
    for m in re.finditer(r"^REF (\S+) mismatches (\d+) of (\d+) \(exact (\d+), start excluded (\d+)\)", t, re.M): refs.setdefault(m.group(1), []).append((arm, k, int(m.group(2)), int(m.group(4)), int(m.group(5))))
weak, raw, res = [], [], {}   # res[(wl, shape, arm)] = (clean pairs, median, lo, hi, collision, width)
def fig(wl, shape, arm):
    rows = []
    for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
        key = f"{wl}.{shape}"
        if w == wl and a in ("A", arm) and key in vals: rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": vals[key], **meta})
    if not rows: return (wl, shape, arm, None, "")
    p = f"{D}/fig-{wl}-{shape}-{arm}vA.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    return (wl, shape, arm, rows, out)
tasks = [(wl, s, arm) for wl in WLS for s, _ in SHAPES for arm in ("B", "Z")]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex: outs = list(ex.map(lambda a: fig(*a), tasks))
for wl, shape, arm, rows, out in outs:
    label = "probe off vs on" if arm == "B" else "A/A control"
    if rows is None: weak.append(f"{wl} {shape} {label}: no data"); continue
    raw.append(f"== {wl} {shape} {arm} vs A ({label})\n{out}")
    n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    m, lo, hi = (float(med.group(1)), float(med.group(2)), float(med.group(3))) if med else (None, None, None)
    res[(wl, shape, arm)] = (n, m, lo, hi, "COLLISION:" in out, (hi - lo) if med else None)
def med_ms(wl, shape, arm): v = [vals[f"{wl}.{shape}"] for (w, a, k), (vals, _) in runs.items() if w == wl and a == arm and k > 0 and f"{wl}.{shape}" in vals]; return statistics.median(v) if v else None
def rows_pq(wl, shape): s = ans.get((f"{wl}.{shape}", "A")); return sorted(s)[0][1] if s else "?"
def classify(r):
    n, m, lo, hi, coll, w = r
    if n < MINPAIRS or m is None or w > MAXW: return "WEAK"
    if 1 / hi > C10: return "COSTS>10"
    if 1 / hi > C3: return "3-10"
    return "NOT"
CL = {"COSTS>10": "probe costs > 10%", "3-10": "between 3% and 10%", "NOT": "not measurable", "WEAK": "WEAK (not classified)"}
md = ["# ab.py score: cost of #10458's ghost-edge probe (A = main, probe on; B = probe off; Z = A again)\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio B/A = probe-off over probe-on: < 1 means the probe costs time. COST = A/B = 1/ratio, interval [1/hi, 1/lo]. Values: mean ms per query of a run (>= 200 queries, warm-up discarded).\n",
      f"Runs kept (CHECK ok): {len(runs)}; runs without CHECK ok ignored: {nocheck}.\n"]
for g in ("COSTS>10", "3-10", "NOT", "WEAK"):
    md += [f"## {CL[g]}\n", "| graph | shape | what | clean pairs | median B/A | 95% CI B/A | cost A/B [lower, upper] | mean ms A / B | rows per query | A/A (Z/A) | note |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for wl in WLS:
        for s, desc in SHAPES:
            r = res.get((wl, s, "B"))
            if r is None or classify(r) != g: continue
            z = res.get((wl, s, "Z")); n, m, lo, hi, coll, w = r
            note = ("REVERSED (probe-off arm slower)" if lo is not None and lo > C3 else "") + (" COLLISION" if coll else "")
            ma, mb = med_ms(wl, s, "A"), med_ms(wl, s, "B")
            md.append(f"| {wl} | {s} | {desc} | {n} | {'%.3f' % m if m else '-'} | {'[%.3f, %.3f]' % (lo, hi) if m else '-'} | {'[%.3f, %.3f]' % (1 / hi, 1 / lo) if m else '-'} | "
                      f"{'%.4g / %.4g' % (ma, mb) if ma and mb else '-'} | {rows_pq(wl, s)} | {'%.3f [%.3f, %.3f] (%d)' % (z[1], z[2], z[3], z[0]) if z and z[1] else '-'} | {note.strip()} |")
    md.append("")
for wl in WLS:
    for s, _ in SHAPES:
        r = res.get((wl, s, "B"))
        if r is None: continue
        if r[0] < MINPAIRS: weak.append(f"{wl} {s}: {r[0]} clean pairs on probe-off vs on (need {MINPAIRS})")
        elif r[5] is None or r[5] > MAXW: weak.append(f"{wl} {s}: 95% CI of B/A wider than {MAXW} ([{r[2]}, {r[3]}])")
        if r[4]: weak.append(f"{wl} {s}: COLLISION (another timed job overlapped; tools/ab.py)")
md += ["## A/A control (Z vs A), per graph\n", "| graph | figures | with >= 10 clean pairs | CI excludes 1.00 | of those outside [0.97, 1.03] | control |", "|---|---|---|---|---|---|"]
for wl in WLS:
    zs = [(s, res[(wl, s, "Z")]) for s, _ in SHAPES if (wl, s, "Z") in res]
    ok10 = [s for s, z in zs if z[0] >= MINPAIRS and z[1] is not None]; ex = [(s, z) for s, z in zs if z[1] is not None and not (z[2] <= 1.0 <= z[3])]
    out_band = [(s, z) for s, z in ex if z[2] < AA_LO or z[3] > AA_HI]
    good = len(ok10) == len(SHAPES) and len(ex) <= AA_EXCL and not out_band
    if len(ok10) < len(SHAPES): weak.append(f"{wl} A/A control: only {len(ok10)} of {len(SHAPES)} figures have >= {MINPAIRS} clean pairs")
    elif len(ex) > AA_EXCL: weak.append(f"{wl} A/A control: {len(ex)} of {len(SHAPES)} CIs exclude 1.00 (allowed {AA_EXCL}): " + ", ".join(f"{s} [{z[2]}, {z[3]}]" for s, z in ex))
    elif out_band: weak.append(f"{wl} A/A control: CI outside [{AA_LO}, {AA_HI}]: " + ", ".join(f"{s} [{z[2]}, {z[3]}]" for s, z in out_band))
    if any(z[4] for _, z in zs): weak.append(f"{wl} A/A control: COLLISION")
    md.append(f"| {wl} | {len(zs)} | {len(ok10)} | {len(ex)}{(' (' + ', '.join(s for s, _ in ex) + ')') if ex else ''} | {len(out_band)} | {'clean' if good else 'NOT clean'} |")
find = []
for key in sorted({k for k, _ in ans}):
    allv = {arm: ans[(key, arm)] for arm in ("A", "B", "Z") if (key, arm) in ans}
    digs = {d for s in allv.values() for d, _ in s}
    if len(digs) > 1: find.append(f"ANSWERS DIFFER {key}: " + "; ".join(f"{arm} {sorted(d for d, _ in s)}" for arm, s in allv.items()))
for key, l in sorted(refs.items()):
    bad = [x for x in l if x[2] > 0]
    if bad: find.append(f"REF MISMATCH {key}: " + "; ".join(f"arm {a} round {k}: {mm} of 30 differ from the vertex API" for a, k, mm, _, _ in bad[:6]))
find += [f"FAIL {x}" for x in fails[:20]]
md += ["", "## Findings (answers that differ between arms, mismatches against the vertex API, failures; reported, not errors)", ""] + (["- " + x for x in find] if find else ["- none: every shape returned the same answer digest in every run of a graph, and the REF checks agreed."])
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every figure has >= 10 clean pairs and a CI width <= 0.10, the A/A controls are clean, no collision).") + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak)); open(f"{O}/findings.txt", "w").write("".join(x + "\n" for x in find))
print("\n".join(md)); print("WEAK " + "; ".join(weak)[:400] if weak else "ok"); sys.exit(3 if weak else 0)

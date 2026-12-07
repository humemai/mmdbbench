#!/usr/bin/env python3
"""REMOVE WHEN: the wrapper-vs-dsl-load-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wheel>-<shape>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (the tables and the
verdict by the README rule, per wheel and shape), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak). The last line of ab-score.md is `ok` or `WEAK: ...`.
Exit 3 when weak (run_ab.sh then adds 2 rounds, up to MAXR), 0 otherwise. Pattern of ../ingest-index-matrix-ab-laptop-20261026/score.py.
Units: wheel (jvm, native: scored separately, never compared to each other) x shape (docs, graph). Arm A = the wrapper (insert_many / graph_batch), always labelled A in ab.py's input, Z = A again (the A/A control); the compared arm is labelled B in ab.py's input:
ratio compared/A, < 1 = the compared arm is faster (time) or smaller (RSS, bytes). STATEMENT arms: docs B (SQL CONTENT :rows), C (per-row INSERT loop), D (Cypher UNWIND CREATE, documents as vertices), E (SQL CONTENT json text); graph B (SQL CREATE VERTEX + CREATE EDGE by key), C (Cypher).
Figures: total_s (the whole timed load: GATING), peak_rss_mib (reported; the A/A median must lie in [0.95, 1.05]), gen_s, lookup_s, adj_s (reported); db_bytes (deterministic: median of the per-round paired ratio, min and max shown, no CI).
A capped per-row loop arm (LOOP_N / LOOP_NE: fewer rows than rows_total) is compared on the per-row-NORMALISED time (time x rows_total / rows_loaded, a linear model: it understates costs that grow with the row count), in the column labelled 'normalised'; uncapped arms use raw time.
RULE (README.md, written before any timed run). For a statement arm S of a (wheel, shape): the wrapper EARNS ITS KEEP against S when the lower bound of the 95% CI of the median S/A total_s ratio is > 1.05; S makes the wrapper REDUNDANT when the upper bound is < 1.03; otherwise CLOSE.
Cell verdict: REDUNDANT if any statement arm is redundant; EARNS if every statement arm earns; else CLOSE. Valid only when every statement arm has >= 10 clean pairs and a 95% CI width <= 0.10 or <= 0.10 x the median (ratios far from 1), the A/A control has >= 10 clean pairs on total_s and
its CI contains 1.00 and its median RSS ratio lies in [0.95, 1.05], no COLLISION, and the kept JVM runs all got the same maximum heap; else the cell is WEAK (exit 3). Speedup tables: 1/ratio with the interval inverted."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: no noise log (tests)
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
WHEELS = ("jvm", "native"); SHAPES = ("docs", "graph")
STMT = {"docs": [("B", "SQL INSERT CONTENT :rows"), ("C", "per-row INSERT loop"), ("D", "Cypher UNWIND CREATE (vertices)"), ("E", "SQL INSERT CONTENT json text")],
        "graph": [("B", "SQL CREATE VERTEX + CREATE EDGE by key"), ("C", "Cypher UNWIND / MATCH / CREATE")]}
GATE, RSS = "total_s", "peak_rss_mib"; EXTRA = {"docs": ["gen_s", "lookup_s"], "graph": ["gen_s", "lookup_s", "adj_s"]}; TIME_SCALED = ("total_s", "gen_s")
EARN, REDUNDANT, CIW = 1.05, 1.03, 0.10
runs = {}  # (unit, arm, k) -> (values, meta)
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    unit, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f) or "-" not in unit: continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + unit.split("-", 1)[1] + r"\s*$", t, re.M): continue
    runs[(unit, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
def scale(vals): return vals["rows_total"] / vals["rows_loaded"] if vals.get("rows_loaded") and vals.get("rows_total") and vals["rows_loaded"] < vals["rows_total"] else 1.0
capped = {(u, a) for (u, a, k), (v, _) in runs.items() if scale(v) != 1.0}
weak, raw, res = [], [], {}  # res[(unit, arm, figure)] = (clean pairs, median, lo, hi, collision)
heaps = sorted({round(v.get("jvm_heap_max_mib", 0)) for (u, a, k), (v, _) in runs.items() if u.startswith("jvm-")})
if len(heaps) > 1 or (heaps and heaps[0] <= 0): weak.append(f"the kept JVM runs did not all get the same JVM heap (jvm_heap_max_mib {heaps}): the bindings' default follows the RAM the JVM sees")
md = ["# ab.py score: wrapper (insert_many / graph_batch) against plain statements, per wheel\n",
      f"JVM wheel max heap in every kept run: {heaps} MiB (bindings default). Native wheel: explicit -Xmx = 50% of RAM (the wheel default written out). The two wheels are scored separately and never compared.\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio compared-arm / A (A = the wrapper), < 1 means the compared arm is faster (time figures) or smaller (peak RSS). gate = the figure feeds the rule. Z rows are the A/A control (A again). "
      "'normalised' = the arm loaded fewer rows than the others (LOOP_N / LOOP_NE cap) and its time is scaled by rows_total / rows_loaded; shown only for a capped arm.\n",
      "| wheel | shape | compared arm | figure | gate | clean pairs | median ratio | 95% CI | normalised | verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
for w in WHEELS:
    for s in SHAPES:
        unit = f"{w}-{s}"
        for arm, label in STMT[s] + [("Z", "A/A")]:
            norm = (unit, arm) in capped
            for name in [GATE, RSS] + EXTRA[s]:
                rows = []
                for (u, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
                    if u == unit and a in ("A", arm) and name in vals:
                        v = vals[name] * (scale(vals) if name in TIME_SCALED else 1.0)
                        rows.append({"round": k, "arm": "A" if a == "A" else "B", "value": v, **meta})
                if not rows: continue
                p = f"{D}/fig-{unit}-{arm}vA-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
                out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
                raw.append(f"== {unit} {arm} vs A ({label}) {name}\n{out}")
                n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
                ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
                res[(unit, arm, name)] = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll)
                md.append(f"| {w} | {s} | {arm} ({label}) | {name} | {'yes' if name == GATE else ''} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {'normalised' if norm and name in TIME_SCALED else ''} | {ver} |")
                if coll: weak.append(f"{unit} {arm} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
# file bytes: paired per round against A, deterministic
md += ["", "## File bytes of the closed database (deterministic; median of the per-round ratio compared/A [min, max]; D of docs holds vertices, which carry edge-list heads)", "", "| wheel | shape | arm | rounds | ratio | A bytes (median) |", "|---|---|---|---|---|---|"]
for w in WHEELS:
    for s in SHAPES:
        unit = f"{w}-{s}"; ks = sorted({k for (u, a, k) in runs if u == unit and k >= 1})
        for arm, label in STMT[s] + [("Z", "A/A")]:
            rt = [runs[(unit, arm, k)][0]["db_bytes"] / runs[(unit, "A", k)][0]["db_bytes"] for k in ks if (unit, arm, k) in runs and (unit, "A", k) in runs and runs[(unit, "A", k)][0].get("db_bytes")]
            ab = [runs[(unit, "A", k)][0]["db_bytes"] for k in ks if (unit, "A", k) in runs]
            if rt: md.append(f"| {w} | {s} | {arm} ({label}) | {len(rt)} | {statistics.median(rt):.4f} [{min(rt):.4f}, {max(rt):.4f}] | {statistics.median(ab):.0f} |" + (" capped arm: fewer rows, bytes not comparable |" if (unit, arm) in capped else ""))
# the rule
md += ["", "## Verdict by the rule (generated)", "",
       f"Rule (README.md, written before any timed run): per statement arm S, the wrapper EARNS ITS KEEP when the lower CI bound of the S/A total_s median ratio is > {EARN}; S makes it REDUNDANT when the upper bound is < {REDUNDANT}; otherwise CLOSE. Cell: REDUNDANT if any arm is redundant, EARNS if all earn, else CLOSE. "
       f"Valid only with >= 10 clean pairs per arm, CI width <= {CIW} or <= {CIW} x the median, a clean A/A control (>= 10 pairs, CI contains 1.00, RSS median ratio in [0.95, 1.05]), no COLLISION.", "",
       "| wheel | shape | statement arm | total_s pairs | total_s ratio [CI] | normalised | wrapper speedup over S (1/ratio) [CI] | result for this arm |", "|---|---|---|---|---|---|---|---|"]
cell = {}
for w in WHEELS:
    for s in SHAPES:
        unit = f"{w}-{s}"; aa = res.get((unit, "Z", GATE)); aar = res.get((unit, "Z", RSS))
        aa_ok = bool(aa and aa[0] >= 10 and aa[2] is not None and aa[2] <= 1.0 <= aa[3])
        if aa is None or aa[0] < 10: weak.append(f"{unit} A/A control: {aa[0] if aa else 0} clean pairs on total_s (need 10)")
        elif not aa_ok: weak.append(f"{unit} A/A control not clean: total_s CI [{aa[2]}, {aa[3]}] excludes 1.00 (the arms' positions or the machine bias the ratio)")
        if aar is None or aar[1] is None or not (0.95 <= aar[1] <= 1.05): weak.append(f"{unit} A/A peak RSS median ratio {aar[1] if aar else None} outside [0.95, 1.05]")
        outs, valid = [], aa_ok
        for arm, label in STMT[s]:
            r = res.get((unit, arm, GATE)); coll = any(res.get((unit, x, n), (0, 0, 0, 0, False))[4] for x in [a for a, _ in STMT[s]] + ["Z"] for n in (GATE, RSS))
            if r is None or r[0] < 10 or r[1] is None: weak.append(f"{unit} {label}: {r[0] if r else 0} clean pairs on total_s (need 10)"); valid = False; outs.append((arm, "none")); r = (0, None, None, None, False)
            else:
                wd = r[3] - r[2]
                if wd > CIW and wd > CIW * r[1]: weak.append(f"{unit} {label}: total_s CI wider than {CIW} and than {CIW} x the median ([{r[2]}, {r[3]}])"); valid = False
                outs.append((arm, "earns" if r[2] > EARN else "redundant" if r[3] < REDUNDANT else "close"))
            if coll: valid = False
            sp = "%.2f [%.2f, %.2f]" % (1 / r[1], 1 / r[3], 1 / r[2]) if r[1] and r[2] and r[3] else "-"
            md.append(f"| {w} | {s} | {arm} ({label}) | {r[0]} | {'%.3f [%.3f, %.3f]' % (r[1], r[2], r[3]) if r[1] and r[2] is not None else '-'} | {'normalised' if (unit, arm) in capped else ''} | {sp} | {outs[-1][1]} |")
        kinds = [o[1] for o in outs]
        cell[(w, s)] = ("WEAK (not reportable)" if not valid else "REDUNDANT (as fast or faster than: %s)" % ", ".join(a for a, o in outs if o == "redundant") if "redundant" in kinds else "EARNS ITS KEEP (every statement arm slower)" if all(o == "earns" for o in kinds) else "CLOSE")
md += ["", "## Cell verdicts (generated)", "", "| wheel | shape | wrapper |", "|---|---|---|"] + [f"| {w} | {s} | {cell[(w, s)]} |" for w in WHEELS for s in SHAPES]
md += ["", "ok" if not weak else "WEAK: " + "; ".join(weak)]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)

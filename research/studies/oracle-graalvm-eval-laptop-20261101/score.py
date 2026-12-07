#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl for each pair, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables + the verdict lines by
the README rule, thresholds below = the README's, written before any run), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak).
Arms: A = GraalVM CE -O3 Serial (the reference), O = Oracle -O3 Serial, Z = A again (A/A control). (2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': arms P and G and their pairs removed.)
Pairs (ratio second/first; ab.py labels the first arm A and the second B; < 1 = the second arm is faster / smaller): OvA (the Oracle arm against the reference), ZvA (the A/A control). Pairs with an absent arm are skipped.
Figures: PRIMARY warm_lookup_ms, warm_agg_ms, warm_cypher2hop_ms, warm_mixed_ms; SECONDARY ingest_docs_insert_s, ingest_graph_s; RSS warm_peak_rss_mib, ingest_peak_rss_mib; reported (pairs against A only): ingest_docs_total_s, warm_rss_end_mib.
There is NO ship verdict (Oracle GraalVM cannot be shipped by us): per pair only 'faster' / 'slower' / 'no difference' (or 'mixed') and the geomean of the 4 primary medians.
SCORE_NOISE=none: no noise log (tests with synthetic rounds only). OGV_IMG: the img directory (tests). Exit 3 = WEAK, 0 = ok."""
import glob, json, math, os, re, subprocess, sys, importlib.util
_s = importlib.util.spec_from_file_location("imgtable", os.path.join(os.path.dirname(os.path.abspath(__file__)), "imgtable.py")); imgtable = importlib.util.module_from_spec(_s); _s.loader.exec_module(imgtable)   # shared image table (raw / deflated size, generation time, version string), read from the image files
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
IMG = os.environ.get("OGV_IMG") or os.path.expanduser("~/build-scratch/oracle-graalvm-eval-e353330c5c/img")
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
PRIMARY = ["warm_lookup_ms", "warm_agg_ms", "warm_cypher2hop_ms", "warm_mixed_ms"]; SECOND = ["ingest_docs_insert_s", "ingest_graph_s"]; RSSF = ["warm_peak_rss_mib", "ingest_peak_rss_mib"]; REPORTED = ["ingest_docs_total_s", "warm_rss_end_mib"]
# 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x': pairs P/A, G/A, P/O, G/P removed
PAIRS = [("O", "A", "Oracle -O3 Serial vs CE reference"), ("Z", "A", "A/A control")]
# thresholds (README rules; do not change after the first timed run)
MIN_PAIRS, MAX_WIDTH = 10, 0.10            # >= 10 clean pairs on every gating figure, primary CI width <= 0.10
AA_BAND = (0.97, 1.03)                     # Z/A median of every primary and secondary figure
LABEL_GM = 1.00                            # overall label: geomean on the label's side of 1.00, >= 2 primaries with the CI wholly on that side, none with the CI wholly on the other side
runs = {}
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M): continue
    runs[(wl, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
arms = sorted({a for (_, a, _) in runs})
weak, raw, res = [], [], {}   # res[(pair, figure)] = (clean pairs, median, lo, hi, collision)
md = ["# ab.py score: Oracle GraalVM 25.0.4 (GFTC) native images against the GraalVM CE -O3 reference (not what the arcadedb wheels ship)\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio = second arm / first arm of the pair, < 1 means the second arm is faster (time figures) or smaller (peak RSS). 'speedup' = 1 / median ratio. Z/A is the A/A control (Z is a byte copy of A).\n",
      "| pair | meaning | figure | role | clean pairs | median ratio | 95% CI | speedup | ab.py verdict |", "|---|---|---|---|---|---|---|---|---|"]
for second, first, meaning in PAIRS:
    if second not in arms or first not in arms: continue
    pair = f"{second}v{first}"
    figs = [(f, "primary") for f in PRIMARY] + [(f, "secondary") for f in SECOND] + [(f, "RSS") for f in RSSF] + ([(f, "reported") for f in REPORTED] if first == "A" else [])
    for name, role in figs:
        rows = []
        for (w, a, k), (vals, meta) in sorted(runs.items(), key=lambda kv: (kv[0][2], kv[0][1])):
            if a in (first, second) and name in vals: rows.append({"round": k, "arm": "A" if a == first else "B", "value": vals[name], **meta})
        if not rows: continue
        p = f"{D}/fig-{pair}-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {pair} {name}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); m = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        ver = (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]; coll = "COLLISION:" in out
        res[(pair, name)] = (n, float(m.group(1)) if m else None, float(m.group(2)) if m else None, float(m.group(3)) if m else None, coll)
        md.append(f"| {pair} | {meaning} | {name} | {role} | {n} | {m.group(1) if m else '-'} | {'[%s, %s]' % (m.group(2), m.group(3)) if m else '-'} | {'%.3f' % (1 / float(m.group(1))) if m else '-'} | {ver} |")
        if coll: weak.append(f"{pair} {name}: COLLISION (another timed job overlapped; tools/ab.py)")
def r(pair, f): return res.get((pair, f))
def gm(pair): v = [r(pair, f)[1] for f in PRIMARY if r(pair, f) and r(pair, f)[1] is not None]; return math.exp(sum(math.log(x) for x in v) / len(v)) if len(v) == len(PRIMARY) else None
def label(x, words=("faster", "slower")):
    if not x or x[1] is None: return "n/a"
    return words[0] if x[3] < 1.0 else words[1] if x[2] > 1.0 else "no difference"
# weakness: pair counts and CI width on every pair that is reported; the A/A control
for second, first, _ in PAIRS:
    pair = f"{second}v{first}"
    if second == "Z" or second not in arms or first not in arms: continue
    for f in PRIMARY + SECOND:
        x = r(pair, f)
        if not x or x[0] < MIN_PAIRS: weak.append(f"{pair} {f}: {x[0] if x else 0} clean pairs (need {MIN_PAIRS})")
        elif f in PRIMARY and x[3] - x[2] > MAX_WIDTH: weak.append(f"{pair} {f}: CI wider than {MAX_WIDTH} ([{x[2]}, {x[3]}])")
if "Z" in arms:
    bad = []
    for f in PRIMARY + SECOND:
        x = r("ZvA", f)
        if not x or x[0] < MIN_PAIRS: bad.append(f"{f}: {x[0] if x else 0} clean pairs")
        elif not AA_BAND[0] <= x[1] <= AA_BAND[1]: bad.append(f"{f}: median {x[1]} outside {AA_BAND}")
    if bad: weak.append("A/A control (Z vs A) not clean: " + "; ".join(bad))
else: weak.append("no Z arm: no A/A control")
# images
info = {}
for a in "AOZ":   # 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x'
    f = f"{IMG}/{a}/info.txt"
    if os.path.exists(f): info[a] = dict(l.rstrip("\n").split("=", 1) for l in open(f) if "=" in l)
md += ["", "## Images (read at report time from img/<arm>/info.txt and the image files; deflated = what a wheel would store, ZIP_DEFLATED default level)", ""] + imgtable.table(IMG, [a for a in "ACOZ" if a in "AOZ" or os.path.isdir(f"{IMG}/{a}")], f"{O}/zsize.cache.json")
def ratio(a, key):
    try: return float(info[a][key]) / float(info["A"][key])
    except Exception: return None
md += ["", "## Verdicts (generated; labels by the 95% CI of the median ratio: faster = CI wholly below 1.00, slower = wholly above, else no difference; NO ship verdict: Oracle GraalVM cannot be shipped by us)", ""]
verdicts = []
for second, first, meaning in PAIRS:
    pair = f"{second}v{first}"
    if second == "Z" or second not in arms or first not in arms: continue
    g = gm(pair); pl = [label(r(pair, f)) for f in PRIMARY]
    nf, ns = pl.count("faster"), pl.count("slower")
    overall = "n/a (not enough data)" if g is None else "faster" if (g < LABEL_GM and nf >= 2 and ns == 0) else "slower" if (g > LABEL_GM and ns >= 2 and nf == 0) else "no difference" if (nf == 0 and ns == 0) else "mixed (see the per-figure labels)"
    ing = ", ".join(f"{f} {label(r(pair, f))}" for f in SECOND); rss = ", ".join(f"{f} {label(r(pair, f), ('lower', 'higher'))}" for f in RSSF)
    sz, bt = (ratio(second, "size_bytes"), ratio(second, "build_s")) if first == "A" else (None, None)
    prim = ", ".join(f"{f} {l}" for f, l in zip(PRIMARY, pl))
    line = f"VERDICT {pair} ({meaning}): {overall}; warm geomean of the 4 primary medians {'%.3f' % g if g else 'n/a'} (primaries: {prim}); ingest: {ing}; peak RSS: {rss}"
    if first == "A": line += f"; image size vs A {'%.3f' % sz if sz else 'n/a'}x; image generation time vs A {'%.2f' % bt if bt else 'n/a'}x"
    verdicts.append(line); md.append(f"- {line}")
md.append("")
aa = ", ".join(f"{f} {r('ZvA', f)[1]}" for f in PRIMARY + SECOND if r("ZvA", f))
md.append("- A/A control (Z vs A): " + ("not run" if "Z" not in arms else "median ratios " + aa))
md.append("")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure has >= %d clean pairs, primary CI width <= %.2f, A/A clean, no COLLISION)." % (MIN_PAIRS, MAX_WIDTH)) + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)

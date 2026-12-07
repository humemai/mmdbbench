#!/usr/bin/env python3
"""REMOVE WHEN: the native-opt-ab-laptop study is finished. score.py OUTDIR: turns OUTDIR/ab/<wl>.<arm>.<k>.{txt,meta} into per-figure rounds jsonl for each pair, runs tools/ab.py --noise on each, writes OUTDIR/ab-score.md (tables + the verdict by
the README rule, thresholds below = the README's, written before any timed run), OUTDIR/ab.txt (every ab.py output, '== <pair> <figure>' blocks: night_score.sh reads it) and OUTDIR/weak.txt (one line per weakness; empty = not weak).
Pairs (ratio second/first, ab.py labels the first arm A and the second B; < 1 = the second arm is faster / smaller): BvA (-O3 at compat), CvA (v3 at -O2), DvA, ZvA (the A/A control), DvB (v3 at -O3), DvC (-O3 at v3). Pairs with an absent arm are skipped.
Figures: PRIMARY warm_lookup_ms, warm_agg_ms, warm_cypher2hop_ms, warm_mixed_ms (warm_mixed_ms is the inverse of the mixed read throughput); SECONDARY ingest_docs_insert_s, ingest_graph_s; RSS warm_peak_rss_mib, ingest_peak_rss_mib;
reported only (pairs against A): ingest_docs_total_s, warm_rss_end_mib. SCORE_NOISE=none: no noise log (tests with synthetic rounds only). Exit 3 = WEAK, 0 = ok."""
import glob, json, math, os, re, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
IMG = os.path.expanduser("~/build-scratch/native-opt-ab/img")
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
PRIMARY = ["warm_lookup_ms", "warm_agg_ms", "warm_cypher2hop_ms", "warm_mixed_ms"]; SECOND = ["ingest_docs_insert_s", "ingest_graph_s"]; RSSF = ["warm_peak_rss_mib", "ingest_peak_rss_mib"]; REPORTED = ["ingest_docs_total_s", "warm_rss_end_mib"]
PAIRS = [("B", "A", "-O3 vs -O2 at compat"), ("C", "A", "v3 vs compat at -O2"), ("D", "A", "-O3 + v3 vs shipped"), ("Z", "A", "A/A control"), ("D", "B", "v3 vs compat at -O3"), ("D", "C", "-O3 vs -O2 at v3")]
# thresholds (README rules; do not change after the first timed run)
MIN_PAIRS, MAX_WIDTH = 10, 0.10
AA_BAND = (0.97, 1.03)                     # Z/A median of every primary and secondary figure
O3_REGRESS_HI, O3_GM, O3_GAIN_N = 1.03, 0.98, 2   # -O3: no primary CI upper > 1.03, geomean of the 4 primary medians <= 0.98, >= 2 primaries with CI upper < 1.00
SEC_HI, RSS_LO = 1.05, 1.02                # secondary (ingest) CI upper <= 1.05; no peak RSS CI lower > 1.02
M_REGRESS_HI, M_GM, M_GAIN_N, M_SMALL_GM = 1.02, 0.90, 3, 0.97   # -march: no primary CI upper > 1.02, geomean <= 0.90, >= 3 primaries with CI upper < 1.00; "real but small" = geomean <= 0.97 with >= 3 below 1.00
SIZE_MAX, BUILD_MAX = 1.15, 2.0            # image size and build time ratio against the local -O2/compat rebuild (Z) / the shipped image (A)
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
md = ["# ab.py score: -O3 and -march=x86-64-v3 for the native image\n",
      "ab.py --noise, ABBA, round 0 dropped. Ratio = second arm / first arm of the pair, < 1 means the second arm is faster (time figures) or smaller (peak RSS). 'speedup' = 1 / median ratio. Z/A is the A/A control.\n",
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
def have(pair, figs): return all(r(pair, f) and r(pair, f)[1] is not None and r(pair, f)[0] >= MIN_PAIRS for f in figs)
# weakness: pairs-count and CI width on the pairs the rule uses; the A/A control
for pair in ("BvA", "CvA", "DvB", "DvC"):
    if pair[0] not in arms or pair[2] not in arms: continue
    for f in PRIMARY + SECOND:
        x = r(pair, f)
        if not x or x[0] < MIN_PAIRS: weak.append(f"{pair} {f}: {x[0] if x else 0} clean pairs (need {MIN_PAIRS})")
        elif f in PRIMARY and x[3] - x[2] > MAX_WIDTH: weak.append(f"{pair} {f}: CI wider than {MAX_WIDTH} ([{x[2]}, {x[3]}])")
aa_ok = False
if "Z" in arms:
    bad = []
    for f in PRIMARY + SECOND:
        x = r("ZvA", f)
        if not x or x[0] < MIN_PAIRS: bad.append(f"{f}: {x[0] if x else 0} clean pairs")
        elif not AA_BAND[0] <= x[1] <= AA_BAND[1]: bad.append(f"{f}: median {x[1]} outside {AA_BAND}")
    aa_ok = not bad
    if bad: weak.append("A/A control (Z vs A) not clean: " + "; ".join(bad) + " (if Z is a different binary than A, rerun with A_FROM=Z in a new OUT: the build host differs)")
else: weak.append("no Z arm: no A/A control")
# builds
info = {}
for a in "ABCDZ":
    f = f"{IMG}/{a}/info.txt"
    if os.path.exists(f): info[a] = dict(l.rstrip("\n").split("=", 1) for l in open(f) if "=" in l)
md += ["", "## Images (start_stage1.sh / prep.sh)", "", "| arm | flags | build s | size MiB | sha256 | opt level | target |", "|---|---|---|---|---|---|---|"]
for a in "ABCDZ":
    i = info.get(a)
    if i: md.append(f"| {a} | {i.get('flags')} | {i.get('build_s') or '-'} | {int(i['size_bytes']) / 1048576:.1f} | {i.get('sha256', '')[:12]} | {i.get('opt_level')} | {i.get('target_machine')} |")
    elif os.path.exists(f"{IMG}/{a}/NOOP"): md.append(f"| {a} | NOOP (no-op build, not timed) | | | | | |")
def ratio(a, base, key):
    try: return float(info[a][key]) / float(info[base][key])
    except Exception: return None
md += ["", "## Verdict by the rule (generated; thresholds = README PRE-REGISTERED RULES)", ""]
def o3(pair):
    if not have(pair, PRIMARY + SECOND + RSSF): return None, "not enough data"
    pr = [r(pair, f) for f in PRIMARY]; g = gm(pair)
    c = {"no primary regresses (median <= 1.00, CI upper <= %.2f)" % O3_REGRESS_HI: all(x[1] <= 1.0 and x[3] <= O3_REGRESS_HI for x in pr),
         ">= %d primaries with CI upper < 1.00" % O3_GAIN_N: sum(x[3] < 1.0 for x in pr) >= O3_GAIN_N, "geomean of the 4 primary medians <= %.2f (is %.3f)" % (O3_GM, g): g <= O3_GM,
         "ingest CI upper <= %.2f" % SEC_HI: all(r(pair, f)[3] <= SEC_HI for f in SECOND), "peak RSS CI lower <= %.2f" % RSS_LO: all(r(pair, f)[2] <= RSS_LO for f in RSSF)}
    return c, None
def march(pair):
    if not have(pair, PRIMARY + SECOND + RSSF): return None, "not enough data"
    pr = [r(pair, f) for f in PRIMARY]; g = gm(pair)
    c = {"no primary regresses (CI upper <= %.2f)" % M_REGRESS_HI: all(x[3] <= M_REGRESS_HI for x in pr), ">= %d primaries with CI upper < 1.00" % M_GAIN_N: sum(x[3] < 1.0 for x in pr) >= M_GAIN_N,
         "geomean of the 4 primary medians <= %.2f (is %.3f)" % (M_GM, g): g <= M_GM, "ingest CI upper <= %.2f" % SEC_HI: all(r(pair, f)[3] <= SEC_HI for f in SECOND), "peak RSS CI lower <= %.2f" % RSS_LO: all(r(pair, f)[2] <= RSS_LO for f in RSSF)}
    return c, None
def show(title, c, why):
    md.append(f"**{title}**"); md.append("")
    if c is None: md.append(f"- {why}"); md.append(""); return None
    for k, v in c.items(): md.append(f"- {'pass' if v else 'FAIL'}: {k}")
    md.append(""); return all(c.values())
noop_b = os.path.exists(f"{IMG}/B/NOOP")
if "B" not in arms and not noop_b:
    md.append("**-O3: arm B is not part of this output directory (arms %s); arm D (-O3 + v3) was dropped before any timed run (README amendments 2 and 3).**" % "".join(arms)); md.append(""); o3_pass = False
elif noop_b:
    md.append("**Rule N: the -O3 build log says optimization level 2 (CE treats -O3 as -O2): -O3 is a no-op on this toolchain, nothing to adopt; arms B and D were not timed.**"); md.append(""); o3_pass = False
else:
    c, why = o3("BvA"); o3_pass = show("-O3 at the shipped -march=compatibility (B vs A)", c, why)
    sz, bt = ratio("B", "Z" if "Z" in info else "A", "size_bytes"), ratio("B", "Z", "build_s")
    if o3_pass is not None:
        extra = {"image size B/Z <= %.2f (is %s)" % (SIZE_MAX, "%.3f" % sz if sz else "n/a"): bool(sz and sz <= SIZE_MAX), "build time B/Z <= %.1f (is %s)" % (BUILD_MAX, "%.2f" % bt if bt else "n/a"): bool(bt and bt <= BUILD_MAX)}
        for k, v in extra.items(): md.append(f"- {'pass' if v else 'FAIL'}: {k}")
        md.append(""); speed_pass, size_ok = o3_pass, all(extra.values()); o3_pass = speed_pass and size_ok
        g3 = gm("BvA")
        md.append("- side by side (B vs A): speed geomean of the 4 primary medians %s (< 1 = -O3 faster), image size B/Z %s, build time B/Z %s" % ("%.3f" % g3 if g3 else "n/a", "%.3f" % sz if sz else "n/a", "%.2f" % bt if bt else "n/a")); md.append("")
    if o3_pass is not None and not o3_pass and speed_pass and not size_ok and (not bt or bt <= BUILD_MAX) and not (sz and sz <= SIZE_MAX):
        md.append("- **-O3 decision: O6 size limit exceeded: user decision (B passes O1 to O5, i.e. it is faster by the rule's speed criteria; the image is %.2fx the -O2 image against the limit of %.2f; adopting needs the user's override of O6)**" % (sz, SIZE_MAX)); md.append("")
    else:
        md.append(f"- **-O3 decision: {'ADOPT -O3 in the shipped recipe (preview-build.sh -Dnative.opt=-O3, CI workflow, build_wheel.py _build_info text)' if o3_pass else 'keep -O2' if o3_pass is not None else 'undecided (weak)'}**"); md.append("")
pair_m = "DvB" if (o3_pass and "D" in arms) else "CvA"
c, why = march(pair_m); m_pass = show(f"-march=x86-64-v3 at the winning -O level ({pair_m})", c, why)
if m_pass is None: md.append("- **-march decision: undecided (weak)**")
elif m_pass: md.append("- **-march decision: SHIP-COMPLEXITY CANDIDATE: the gain is large enough to justify two libraries + a CPUID check at load (or a separate opt-in package); confirm on mini (a second CPU family) before changing anything; keep compatibility as the default library.**")
else:
    pr = [r(pair_m, f) for f in PRIMARY]; g = gm(pair_m)
    small = g is not None and g <= M_SMALL_GM and sum(x[3] < 1.0 for x in pr if x) >= M_GAIN_N
    md.append("- **-march decision: " + ("real but small (geomean %.3f): keep -march=compatibility, document the x86-64-v3 source build" % g if small else "no effect worth the complexity: keep -march=compatibility") + "**")
md.append("")
md.append("\n**Result: " + ("WEAK, not reportable (" + "; ".join(weak) + ")." if weak else "ok (every gating figure has >= %d clean pairs, primary CI width <= %.2f, A/A clean, no COLLISION)." % (MIN_PAIRS, MAX_WIDTH)) + "**")
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(w + "\n" for w in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)

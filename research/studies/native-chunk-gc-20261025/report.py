#!/usr/bin/env python3
"""REMOVE WHEN: the native-chunk-gc study (README in this folder) is finished.
report.py [RAWDIR] [--readme README.md]: read every raw/<backend>.<workload>.<chunk>.r<rep>.gclog.gz (+ .meta), write runs.tsv and results.md, evaluate the pre-registered decision rule (README) and, with --readme, replace the block between
<!-- RESULTS --> and <!-- /RESULTS --> in README.md by results.md. GC parsing = ../native-xms-ab-laptop-20261023/gcsum.py (same regexes): native `-XX:+PrintGC -XX:+VerboseGC`, copied MB per young GC = Survivor after + (Old after - Old before);
JVM G1 `-Xlog:gc` (no copied figure). GC share = total pause / wall of the timed phase. Peak RSS = VmHWM at the end of the process. Exit 1 when an arm lacks 3 clean runs."""
import glob, gzip, json, os, re, statistics as st, sys
H = os.path.dirname(os.path.abspath(__file__)); args = [x for x in sys.argv[1:] if not x.startswith("--")]; RAW = args[0] if args and not args[0].endswith(".md") else os.path.join(H, "raw")
NAT = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \((.+?)\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms")
G1 = re.compile(r"\[(\d+\.\d+)s\]\[info\]\[gc\s*\] GC\((\d+)\) Pause (Young|Full|Remark|Cleanup)\b([^\n]*?) (\d+)M->(\d+)M\((\d+)M\) (\d+\.\d+)ms")
SP = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\)   (Eden|Survivor|Old|Free): (\d+\.\d+)M->(\d+\.\d+)M")
RES = re.compile(r"^RESULT (\w+) (\S+) ", re.M)
SIZES = {"docs": ["1000", "5000", "10000", "20000", "100000"], "graph": ["1000", "5000", "20000", "100000", "def"]}; DEFAULT = {"docs": "10000", "graph": "def"}
def parse(path):
    t = gzip.open(path, "rt", errors="replace").read(); r = {k: float(v) for k, v in RES.findall(t)}
    g = {}; sysgc = 0
    for m in NAT.finditer(t): g[int(m.group(2))] = ("young" if m.group(3) == "Incremental" else "full", float(m.group(5)), float(m.group(6)), float(m.group(7)), m.group(4))
    kind = "native"
    if not g:
        kind = "g1"
        for m in G1.finditer(t): g[int(m.group(2))] = ({"Young": "young", "Full": "full"}.get(m.group(3), "other"), float(m.group(5)), float(m.group(6)), float(m.group(8)), m.group(4))
    ys = [(n, v) for n, v in sorted(g.items()) if v[0] == "young"]; fs = [v for v in g.values() if v[0] == "full"]
    copied = None; eden = []
    if kind == "native":
        sp = {(int(m.group(2)), m.group(3)): (float(m.group(4)), float(m.group(5))) for m in SP.finditer(t)}
        copied = 0.0
        for n, v in ys:
            s, o, e = sp.get((n, "Survivor")), sp.get((n, "Old")), sp.get((n, "Eden"))
            if s and o: copied += s[1] + (o[1] - o[0])
            if e: eden.append(e[0])
    wall = r.get("phase_wall_ms", 0) / 1000; tot = sum(v[3] for v in g.values()) / 1000
    return {"kind": kind, "young": len(ys), "full": len(fs), "full_sysgc": sum(1 for v in fs if "System.gc" in v[4]), "gc_s": tot, "young_s": sum(v[3] for _, v in ys) / 1000,
            "copied_gb": copied / 1024 if copied is not None else None, "mb_per_young": (copied / len(ys)) if copied is not None and ys else None, "eden_mb": st.mean(eden) if eden else None,
            "wall_s": wall, "share": tot / wall if wall else None, "rss": r.get("peak_rss_mib"), "check": "CHECK ok" in t, "g1": "Using G1" in t}
runs = {}; bad = []
for p in sorted(glob.glob(os.path.join(RAW, "*.gclog.gz"))):
    name = os.path.basename(p)[:-9]; be, wl, ch, rep = name.split("."); meta = json.load(open(p[:-9] + ".meta")); x = parse(p)
    x.update(rep=int(rep[1:]), rc=meta["rc"], proc_wall_s=meta["proc_wall_s"], load=(meta["load_start"], meta["load_end"]))
    if not (meta["rc"] == 0 and meta["ok"] and x["check"] and x["young"] > 0 and x["rss"] and x["wall_s"] and (be == "native" or x["g1"])): bad.append(name)
    runs.setdefault((be, wl, ch), []).append(x)
def med(xs, k): v = [x[k] for x in xs if x[k] is not None]; return st.median(v) if v else None
def rng(xs, k, f="%.2f", sc=1.0):
    v = [x[k] * sc for x in xs if x[k] is not None]
    return "n/a" if not v else (f % st.median(v)) + " [" + (f % min(v)) + "-" + (f % max(v)) + "]"
out = ["Cells are median [min-max] over the 3 runs. GB copied = native `-XX:+VerboseGC` (Survivor after + Old growth, young GCs); GC share = total pause / wall of the timed phase; peak RSS = VmHWM; wall is indicative only (3 lanes side by side).", ""]
tsv = ["backend\tworkload\tchunk\trep\tyoung\tfull\tfull_sysgc\tcopied_gb\tmb_per_young\teden_mb\tgc_s\tphase_wall_s\tgc_share\tpeak_rss_mib\tproc_wall_s\tload_start\tload_end"]
for be in ("native", "jvm"):
    for wl in ("docs", "graph"):
        out += [f"### {be} wheel, {wl} ({'1M documents, UNIQUE index' if wl == 'docs' else '200k vertices + 500k edges'})", "",
                "| commit size | runs | young GCs | full GCs | copied GB | copied MB per young GC | eden MB | GC pause s | GC share % | peak RSS MiB | phase wall s |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for ch in SIZES[wl]:
            xs = sorted(runs.get((be, wl, ch), []), key=lambda x: x["rep"])
            if not xs: out.append(f"| {ch} | 0 | MISSING |||||||||"); bad.append(f"{be}.{wl}.{ch} missing"); continue
            lab = ch + (" (default)" if ch == DEFAULT[wl] else "") if ch != "def" else "def (default)"
            out.append(f"| {lab} | {len(xs)} | {rng(xs, 'young', '%.0f')} | {rng(xs, 'full', '%.0f')} | {rng(xs, 'copied_gb')} | {rng(xs, 'mb_per_young', '%.1f')} | {rng(xs, 'eden_mb', '%.0f')} | {rng(xs, 'gc_s')} | {rng(xs, 'share', '%.1f', 100)} | {rng(xs, 'rss', '%.0f')} | {rng(xs, 'wall_s', '%.1f')} |")
            if len(xs) != 3: bad.append(f"{be}.{wl}.{ch} has {len(xs)} runs")
            for x in xs: tsv.append("\t".join(str(v) for v in (be, wl, ch, x["rep"], x["young"], x["full"], x["full_sysgc"], x["copied_gb"], x["mb_per_young"], x["eden_mb"], round(x["gc_s"], 3), x["wall_s"], x["share"], x["rss"], x["proc_wall_s"], x["load"][0], x["load"][1])))
        out.append("")
# decision rule (README): native cells only
out += ["### Decision rule, native cells", "", "S is a candidate when (1) median C(S) <= 0.70 x median C(D) and max C(S) < min C(D); (2) median R(S) <= median R(D) + (max R(D) - min R(D)); (3) W <= 1.05 x median W(D) in each of its 3 runs. D = 10000 (docs), def (graph).", "",
        "| cell | size | C ratio S/D (median) | max C(S) < min C(D) | RSS median S vs limit | worst W(S)/median W(D) | 1 | 2 | 3 | candidate |", "|---|---|---|---|---|---|---|---|---|---|"]
cands = []
for wl in ("docs", "graph"):
    D = runs.get(("native", wl, DEFAULT[wl]), [])
    if len(D) < 3: continue
    cD = [x["copied_gb"] for x in D]; rD = [x["rss"] for x in D]; wD = st.median(x["wall_s"] for x in D)
    for ch in SIZES[wl]:
        if ch == DEFAULT[wl]: continue
        S = runs.get(("native", wl, ch), [])
        if len(S) < 3: continue
        cS = [x["copied_gb"] for x in S]; rS = [x["rss"] for x in S]
        ratio = st.median(cS) / st.median(cD); r1 = ratio <= 0.70 and max(cS) < min(cD); lim = st.median(rD) + (max(rD) - min(rD)); r2 = st.median(rS) <= lim
        worst = max(x["wall_s"] for x in S) / wD; r3 = worst <= 1.05; ok = r1 and r2 and r3
        if ok: cands.append((wl, ch))
        out.append(f"| native {wl} | {ch} | {ratio:.2f} | {'yes' if max(cS) < min(cD) else 'no'} | {st.median(rS):.0f} vs {lim:.0f} | {worst:.2f} | {'pass' if r1 else 'FAIL'} | {'pass' if r2 else 'FAIL'} | {'pass' if r3 else 'FAIL'} | {'**CANDIDATE**' if ok else 'no'} |")
out += ["", "Candidates: " + (", ".join(f"{wl} {ch}" for wl, ch in cands) if cands else "none"), ""]
if bad: out += ["Incomplete or failed runs: " + "; ".join(sorted(set(bad))), ""]
# generated verdict and observations
def line(be, wl, ch):
    xs = runs.get((be, wl, ch), [])
    return xs if len(xs) == 3 else None
ver = ["### Verdict by the rule (generated)", ""]
if bad: ver += ["**Incomplete data: the verdict below is provisional** (" + "; ".join(sorted(set(bad))) + ").", ""]
ver += ["Candidates (native cells): " + (", ".join(f"{wl} {ch}" for wl, ch in cands) if cands else "none") + ".",
        "Timed ab.py study warranted: " + ("yes, for " + ", ".join(f"{wl} commit size {ch}" for wl, ch in cands) if cands else "no (no size passed the rule)") + ".", ""]
obs = ["### Observations (generated)", ""]
for wl in ("docs", "graph"):
    D = line("native", wl, DEFAULT[wl])
    if not D: continue
    cD = st.median(x["copied_gb"] for x in D); pD = st.median(x["mb_per_young"] for x in D); yD = st.median(x["young"] for x in D); sD = st.median(x["share"] for x in D)
    parts = []
    for ch in SIZES[wl]:
        S = line("native", wl, ch)
        if S and ch != DEFAULT[wl]: parts.append(f"{ch}: {st.median(x['copied_gb'] for x in S) / cD:.2f}x copied GB, {st.median(x['young'] for x in S) / yD:.2f}x young GCs, {st.median(x['mb_per_young'] for x in S):.1f} MB per GC")
    obs.append(f"- native {wl}: default {DEFAULT[wl]} copies {cD:.2f} GB in {yD:.0f} young GCs ({pD:.1f} MB per GC, GC share {sD * 100:.1f}%). Other sizes vs default: " + "; ".join(parts) + ".")
    allc = [st.median(x["copied_gb"] for x in runs[("native", wl, ch)]) for ch in SIZES[wl] if line("native", wl, ch)]
    if allc: obs.append(f"  Spread of the median copied GB over all sizes: {min(allc):.2f}-{max(allc):.2f} GB (max/min {max(allc) / min(allc):.2f}).")
for wl in ("docs", "graph"):
    sh = [st.median(x["share"] for x in runs[("jvm", wl, ch)]) * 100 for ch in SIZES[wl] if line("jvm", wl, ch)]
    yy = [st.median(x["young"] for x in runs[("jvm", wl, ch)]) for ch in SIZES[wl] if line("jvm", wl, ch)]
    ff = [st.median(x["full"] for x in runs[("jvm", wl, ch)]) for ch in SIZES[wl] if line("jvm", wl, ch)]
    sg = [st.median(x["full_sysgc"] for x in runs[("jvm", wl, ch)]) for ch in SIZES[wl] if line("jvm", wl, ch)]
    if sh: obs.append(f"- JVM {wl} (contrast): GC share {min(sh):.1f}-{max(sh):.1f}% over the sizes, median young GCs {min(yy):.0f}-{max(yy):.0f}, median full GCs {min(ff):.0f}-{max(ff):.0f} (of which caused by System.gc(): {min(sg):.0f}-{max(sg):.0f}).")
out += ver + obs + [""]
open(os.path.join(H, "runs.tsv"), "w").write("\n".join(tsv) + "\n"); md = "\n".join(out); open(os.path.join(H, "results.md"), "w").write(md + "\n")
if "--readme" in sys.argv:
    rp = os.path.join(H, "README.md"); t = open(rp).read(); blk = "<!-- RESULTS -->\n" + md + "\n<!-- /RESULTS -->"
    t = re.sub(r"<!-- RESULTS -->.*?<!-- /RESULTS -->", lambda m: blk, t, flags=re.S) if "<!-- RESULTS -->" in t else t + "\n## Results (generated by report.py from raw/)\n\n" + blk + "\n"
    open(rp, "w").write(t)
print(md); sys.exit(1 if bad else 0)

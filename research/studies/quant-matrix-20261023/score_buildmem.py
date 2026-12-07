#!/usr/bin/env python3
"""score_buildmem.py OUTDIR: the build-memory tables from OUTDIR/BUILDMEM/ARM.REP.{log,gc.log,mem.tsv}. Two tables: ArcadeDB (NONE INT8 BINARY PRODUCT, 1M, build_index.py) and "jvector directly, not reachable through ArcadeDB today" (PQ, NVQ).
Per run: window = PHASE index_start..index_end (CREATE INDEX + graph build; for jvector: PQ training + encode + graph + file writes), whole = the process. Figures: peak RSS (process tree, 1 s samples), peak cgroup anon (1 s), cgroup memory.peak (kernel, INCLUDES page cache),
peak heap in use before a GC (max of the GC log's 'before' value in the window: a ceiling that the collector's laziness raises), peak live heap (max 'after' value), heap in use after a forced GC at the end, GC pause share of the window (pauses only; concurrent GC threads not counted),
index files (everything but the records and the schema files). Cells: median [min-max] over the repeats. stdlib only."""
import glob, os, re, statistics, sys
MB = 1048576.0; D = os.path.join(sys.argv[1], "BUILDMEM")
def mb(v, u): return float(v) * {"K": 1 / 1024, "M": 1, "G": 1024}[u]
def phases(log):
    ph = {}
    for l in open(log, errors="replace"):
        m = re.match(r"PHASE (\S+) ([\d.]+) (\d+)", l)
        if m: ph[m.group(1)] = (float(m.group(2)), int(m.group(3)))
    return ph
GC = re.compile(r"\[([\d.]+)s\].*?Pause (.+?) (\d+)([KMG])->(\d+)([KMG])\((\d+)([KMG])\) ([\d.]+)ms")
def gcstats(path, t0, t1):
    b = a = c = p = 0.0; n = full = 0
    try: lines = open(path, errors="replace").read().splitlines()
    except OSError: return None
    for l in lines:
        m = GC.search(l)
        if not m: continue
        t = float(m.group(1)) * 1000
        if not (t0 <= t <= t1): continue
        b = max(b, mb(m.group(3), m.group(4))); a = max(a, mb(m.group(5), m.group(6))); c = max(c, mb(m.group(7), m.group(8))); p += float(m.group(9)); n += 1; full += "Full" in m.group(2)
    return dict(before=b, after=a, committed=c, pause_ms=p, n=n, full=full)
def kv(log, key):
    m = re.search(key + r"=(\S+)", " ".join(l for l in open(log, errors="replace") if l.startswith("MEMSUM")))
    return float(m.group(1)) if m and m.group(1) not in ("None", "max") else None
def cls(f):
    if ".bucket" in f: return "records"
    if ".vecgraph" in f or f.endswith(".vecpq") or f.endswith(".vecordmap") or ".lsmvecidx" in f: return "index"
    return "other"
def run(path):
    base = path[:-4]; ph = phases(path); r = {}
    if "index_start" not in ph or "index_end" not in ph: return None
    (e0, u0), (e1, u1) = ph["index_start"], ph["index_end"]; r["win_s"] = e1 - e0
    r["peak_rss_win"] = r["peak_rss_all"] = r["peak_anon_win"] = 0.0
    try:
        for l in open(base + ".mem.tsv"):
            t, rss, cur, an, fl = map(float, l.split())
            r["peak_rss_all"] = max(r["peak_rss_all"], rss)
            if e0 <= t <= e1 + 1: r["peak_rss_win"] = max(r["peak_rss_win"], rss); r["peak_anon_win"] = max(r["peak_anon_win"], an)
    except OSError: return None
    r["peak_rss_all_k"] = kv(path, "peak_rss_mb"); r["cg_peak"] = kv(path, "cg_peak_mb"); r["oom"] = kv(path, "oom_kill")
    g = gcstats(base + ".gc.log", u0, u1)
    if g: r.update(heap_before=g["before"], heap_after=g["after"], gc_share=100.0 * g["pause_ms"] / max(1.0, (u1 - u0)), gc_full=g["full"])
    m = re.search(r"heap_after_gc_mb ([\d.]+)", open(path, errors="replace").read()); r["heap_final"] = float(m.group(1)) if m else None
    idx = 0
    for l in open(path, errors="replace"):
        m = re.match(r"FILES (\S+) (\d+)", l)
        if m and m.group(1) != "TOTAL" and cls(m.group(1)) == "index": idx += int(m.group(2))
        m = re.match(r"SIZE .*total_bytes=(\d+)", l)
        if m: idx = int(m.group(1))
    r["index_mb"] = idx / MB
    return r
def cell(vals, f="%.0f"):
    v = [x for x in vals if x is not None]
    if not v: return "-"
    return (f % statistics.median(v)) + ("" if len(v) == 1 else " [" + f % min(v) + "-" + f % max(v) + "]")
COLS = [("peak RSS all MiB", "peak_rss_all"), ("peak RSS index MiB", "peak_rss_win"), ("peak cgroup anon MiB", "peak_anon_win"), ("cgroup memory.peak MiB (incl cache)", "cg_peak"), ("heap before GC MiB", "heap_before"),
        ("live heap after GC MiB", "heap_after"), ("heap after final GC MiB", "heap_final"), ("GC pause share %", "gc_share"), ("index files MiB", "index_mb"), ("index window s", "win_s")]
def table(arms):
    rows = []
    for arm in arms:
        rs = [x for x in (run(p) for p in sorted(glob.glob(os.path.join(D, arm + ".*.log")))) if x]
        if rs: rows.append((arm, rs))
    if not rows: print("(no finished run)\n"); return
    print("| arm | runs | " + " | ".join(c[0] for c in COLS) + " |"); print("|---|---|" + "---|" * len(COLS))
    for arm, rs in rows: print(f"| {arm} | {len(rs)} | " + " | ".join(cell([r.get(k) for r in rs], "%.1f" if k in ("gc_share", "index_mb") else "%.0f") for _, k in COLS) + " |")
    print("oom_kill per run: " + ", ".join(f"{a}:{[r.get('oom') for r in rs]}" for a, rs in rows) + "\n")
print("## Index build memory at 1M, ArcadeDB (build_index.py in a memory-capped container; untimed; each cell median [min-max] over the repeats)\n"); table(["NONE", "INT8", "BINARY", "PRODUCT"])
print("## jvector directly, not reachable through ArcadeDB today (JvBuildMem.java, jvector 4.0.1; PRODUCT graph parameters; untimed)\n"); table(["PQ", "NVQ"])
print("recall@10 and size (jvector directly; recall over the matrix queries (1,000 at 1M) against the exact neighbours; rerankK = candidates re-ranked = beam width):\n")
print("| arm | rerankK | recall@10 (per run) | graph file MiB | PQ file MiB | NVQ vectors MiB | fp32 corpus MiB |"); print("|---|---|---|---|---|---|---|")
for arm in ("PQ", "NVQ"):
    ruts = {}; sz = []
    for p in sorted(glob.glob(os.path.join(D, arm + ".*.log"))):
        for l in open(p, errors="replace"):
            m = re.match(r"RES .*rerankK=(\d+) recall10=([\d.]+)", l)
            if m: ruts.setdefault(int(m.group(1)), []).append(float(m.group(2)))
            m = re.match(r"SIZE .*graph_bytes=(\d+) pq_bytes=(\d+) .*nvq_bytes_total=(\d+) fp32_bytes=(\d+)", l)
            if m: sz.append([int(x) / MB for x in m.groups()])
    if sz:
        s = [statistics.median(c) for c in zip(*sz)]
        for k, v in sorted(ruts.items()): print(f"| {arm} | {k} | {', '.join('%.4f' % x for x in v)} | {s[0]:.1f} | {s[1]:.1f} | {s[2]:.1f} | {s[3]:.1f} |")

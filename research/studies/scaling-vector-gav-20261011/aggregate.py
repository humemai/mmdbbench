#!/usr/bin/env python3
"""aggregate.py: reads out/vec-*.txt and out/gav-*.txt, writes results.md (tables: median [min-max] over repetitions, and for every curve the size ratio,
the value ratio and the log-log exponent between neighbouring sizes, all computed here). Nothing in results.md is typed by hand."""
import glob, math, re, statistics as st, sys, os, collections

D = os.path.dirname(os.path.abspath(__file__))
out = []

def kv(line):
    return dict(re.findall(r'(\w+)=([^\s]+)', line))

def num(x):
    try: return float(x)
    except: return None

def fmt(v):
    if v is None: return "-"
    if abs(v) >= 100: return f"{v:.0f}"
    if abs(v) >= 10: return f"{v:.1f}"
    if abs(v) >= 1: return f"{v:.2f}"
    return f"{v:.3f}"

def cell(vals):
    vals = [v for v in vals if v is not None]
    if not vals: return "-"
    return f"{fmt(st.median(vals))} [{fmt(min(vals))}-{fmt(max(vals))}] (n={len(vals)})"

def curve(title, sizes, series):
    """series: dict metric -> {size: [values]} ; prints median table + exponents between neighbouring sizes"""
    out.append(f"\n### {title}\n")
    out.append("| metric | " + " | ".join(f"{s:,}" for s in sizes) + " | " + " | ".join(f"x{sizes[i+1]/sizes[i]:.2f} size: x value (exponent)" for i in range(len(sizes)-1)) + " |")
    out.append("|---|" + "---|" * (len(sizes) + len(sizes) - 1))
    for m, d in series.items():
        meds = [st.median(d[s]) if d.get(s) else None for s in sizes]
        ex = []
        for i in range(len(sizes)-1):
            a, b = meds[i], meds[i+1]
            if a and b and a > 0 and b > 0:
                r = b / a
                ex.append(f"x{r:.2f} ({math.log(r)/math.log(sizes[i+1]/sizes[i]):.2f})")
            else: ex.append("-")
        out.append(f"| {m} | " + " | ".join(cell(d.get(s, [])) for s in sizes) + " | " + " | ".join(ex) + " |")

def parse(path):
    r = collections.OrderedDict(); files = collections.defaultdict(dict); mem = {}
    ok = False
    for l in open(path, errors="ignore"):
        if l.startswith("# exit 0"): ok = True
        if l.startswith("RESULT "):
            body = l[7:].rstrip()
            parts = body.split()
            tag = parts[0] if parts and "=" not in parts[0] else ""
            if parts and parts[0].startswith("viewrow_"):
                r[parts[0]] = body[len(parts[0]):].strip(); continue
            if parts and parts[0].startswith("plan_"): continue
            for k, v in kv(body).items():
                r[(tag + ":" if tag else "") + k] = v
        elif l.startswith("FILE "):
            _, tag, name, size = l.split()
            files[tag][name] = int(size)
        elif l.startswith("MEM "):
            p = l.split(); mem[p[1]] = kv(l)
        elif l.startswith("SUMMARY"):
            r["summary"] = l.strip()
    return ok, r, files, mem

# ---------------- vectors
vec = collections.defaultdict(lambda: collections.defaultdict(list))   # (sim) -> metric -> size -> list ; built below
raw = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
for p in sorted(glob.glob(D + "/out/vec-*-rep*.txt")):
    m = re.search(r"vec-(\w+)-(\d+)-rep(\d+)\.txt", p)
    sim, n, rep = m.group(1), int(m.group(2)), int(m.group(3))
    ok, r, files, mem = parse(p)
    if not ok: continue
    d = raw[sim]
    def put(name, v):
        if v is not None: d[name][n].append(v)
    put("load us/vector", num(r.get("load_us_per_vec")))
    put("index build us/vector", num(r.get("index_build_us_per_vec")))
    put("index build total s", num(r.get("index_build_s")))
    fl = files.get("final", {})
    idx = sum(v for k, v in fl.items() if "lsmvecidx" in k or "vecgraph" in k)
    put("index files on disk, bytes/vector", idx / n)
    put("data bucket on disk, bytes/vector", sum(v for k, v in fl.items() if k.endswith(".bucket")) / n)
    put("index files on disk, MB", idx / 2**20)
    put("RSS peak (VmHWM) after index build, MB", num(mem.get("after-index-build", {}).get("vmHWM_MB")))
    put("RSS peak (VmHWM) whole run, MB", num(mem.get("after-reopen-queries", {}).get("vmHWM_MB")))
    put("RSS peak per vector, bytes", (num(mem.get("after-reopen-queries", {}).get("vmHWM_MB")) or 0) * 2**20 / n)
    put("GC share of index build", num(r.get("index_gc_share")))
    put("GC ms during fresh query pass", num(r.get("fresh:query_pass_gc_ms")))
    put("GC ms during reopen query pass", num(r.get("reopen:query_pass_gc_ms")))
    put("heap live delta by index (after GC), MB", num(r.get("heap_live_delta_MB")))
    put("heap live delta per vector, bytes", (num(r.get("heap_live_delta_MB")) or 0) * 2**20 / n)
    put("fresh first query ms", num(r.get("fresh:first_query_ms")))
    put("fresh query p50 ms", num(r.get("fresh:p50_ms")))
    put("fresh query p99 ms", num(r.get("fresh:p99_ms")))
    put("fresh recall@10 mean", num(r.get("fresh:recall10_mean")))
    put("fresh recall@10 min", num(r.get("fresh:recall10_min")))
    put("reopen s", num(r.get("reopen_s")))
    put("reopen first query ms", num(r.get("reopen:first_query_ms")))
    put("reopen query p50 ms", num(r.get("reopen:p50_ms")))
    put("reopen query p99 ms", num(r.get("reopen:p99_ms")))
    put("reopen recall@10 mean", num(r.get("reopen:recall10_mean")))
    put("wrong-shape answers (dead+dup+short, sum)", sum(num(r.get(f"{t}:{k}")) or 0 for t in ("fresh", "reopen") for k in ("dead", "dup", "short")))
    put("max distance error", max(num(r.get("fresh:maxDistErr")) or 0, num(r.get("reopen:maxDistErr")) or 0))
out.append("# Results (generated by aggregate.py; median [min-max] over repetitions)\n")
out.append("Exponent = log(value ratio) / log(size ratio) between neighbouring sizes of the medians. 1.00 = linear in n, 0 = flat. Per-vector rows: an exponent above 0 means cost per item grew.")
for sim in ("COSINE", "EUCLIDEAN"):
    if raw[sim]:
        sizes = sorted({s for d in raw[sim].values() for s in d})
        curve(f"Curve A, LSM_VECTOR {sim}, 128 d fp32, SIFT1M prefix, k=10 efSearch=100", sizes, raw[sim])

# ---------------- GAV
import json
gav = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
fails = collections.defaultdict(list)
for p in sorted(glob.glob(D + "/out/gav-*-rep*.txt")):
    m = re.search(r"gav-(\w+)-(\d+)-rep(\d+)\.txt", p)
    mode, n, rep = m.group(1), int(m.group(2)), int(m.group(3))
    ok, r, files, mem = parse(p)
    if not ok:
        fails[(mode, n)].append(f"rep{rep}: run did not finish (exit != 0)"); continue
    d = gav[mode]
    def put(name, v):
        if v is not None: d[name][n].append(v)
    g = lambda k: num(r.get(f"{mode}:{k}"))
    for lab in ("full_pre", "anch_pre", "anch_post", "full_post"):
        fl = [k for k in r if k.startswith(f"{mode}:{lab}:query_failed")]
        if fl: fails[(mode, n)].append(f"rep{rep}: {lab} -> {r[fl[0]]}")
    if r.get("summary", "").endswith("BAD"): fails[(mode, n)].append(f"rep{rep}: SUMMARY BAD")
    if mode == "NONE":
        put("mutation tx work ms (1,000 vertices + 5,000 edges, before commit)", g("mutate_work_ms"))
        put("commit ms (no view)", g("commit_ms"))
        put("RSS peak (VmHWM) whole run, MB", num(mem.get("after-close", {}).get("vmHWM_MB")))
        continue
    put("time to READY ms (CREATE issued -> READY)", g("ready_ms"))
    put("time to READY us/vertex", (g("ready_ms") or 0) * 1000 / n if g("ready_ms") else None)
    vr = {}
    try: vr = json.loads(r.get("viewrow_after_build", "{}"))
    except Exception: pass
    put("view buildDurationMs (engine's own)", num(vr.get("buildDurationMs")))
    put("view memoryUsageBytes, MB", (num(vr.get("memoryUsageBytes")) or 0) / 2**20 if vr.get("memoryUsageBytes") else None)
    put("heap live delta by view (after GC), MB", num(r.get("heap_live_delta_MB")))
    put("RSS peak (VmHWM) before view, MB", num(mem.get("before-view", {}).get("vmHWM_MB")))
    put("RSS peak (VmHWM) after view READY, MB", num(mem.get("after-view-ready", {}).get("vmHWM_MB")))
    put("RSS peak (VmHWM) whole run, MB", num(mem.get("after-close", {}).get("vmHWM_MB")))
    put("FULL 2-hop count: first query ms (before mutation)", g("full_pre:first_query_ms"))
    put("FULL 2-hop count: second query ms (before mutation)", g("full_pre:second_query_ms"))
    put("FULL 2-hop: GC ms during the 5 queries", g("full_pre:gc_ms"))
    put("ANCHORED 2-hop (a.pid<50000, 5M paths): first query ms", g("anch_pre:first_query_ms"))
    put("ANCHORED 2-hop: second query ms", g("anch_pre:second_query_ms"))
    put("mutation tx work ms (before commit)", g("mutate_work_ms"))
    put("commit ms (with view)", g("commit_ms"))
    put("update: commit return -> status READY ms", g("update_to_ready_ms"))
    put("update: commit return -> ANCHORED count correct ms", g("update_to_correct_anchored_ms"))
    put("ANCHORED first query after mutation ms", g("anch_post:first_query_ms"))
    put("FULL first query after mutation ms", g("full_post:first_query_ms"))
    put("FULL second query after mutation ms", g("full_post:second_query_ms"))
    put("view files on disk, bytes", sum(v for k, v in files.get("final", {}).items() if re.search("csr|gav|view", k, re.I)))
out.append("\n## Curve B: Graph Analytical View, degree 10\n")
for mode in ("SYNCHRONOUS", "ASYNCHRONOUS", "NONE"):
    if gav[mode]:
        sizes = sorted({s for d in gav[mode].values() for s in d})
        curve(f"Curve B, GAV UPDATE MODE {mode}" if mode != "NONE" else "Curve B baseline, same mutation with NO view", sizes, gav[mode])
out.append("\n### Failures and wrong answers (per mode and size)\n")
for k in sorted(fails): out.append(f"- {k[0]} {k[1]:,}: " + "; ".join(fails[k]))
if not fails: out.append("- none")
open(D + "/results.md", "w").write("\n".join(out) + "\n")
print("wrote results.md", len(out), "lines")

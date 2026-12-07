#!/usr/bin/env python3
"""make_table.py LOGDIR: NMT timeline tables from logs/*.jsonl (probe.py). Prints markdown: per run a down-sampled timeline (MiB) and a
per-category growth slope (MiB per million rows ingested, least squares over the ingest phase), plus the cgroup residual
(anon - NMT total - python corpus)."""
import glob, json, os, sys
D = sys.argv[1] if len(sys.argv) > 1 else "logs"
CATS = ["Java Heap", "Class", "Thread", "Code", "GC", "Compiler", "Internal", "Other", "Symbol", "Native Memory Tracking", "Arena Chunk", "Shared class space", "Metaspace", "Tracing", "Arguments", "Module", "Synchronizer", "Serviceability", "Logging", "Safepoint", "Statistics", "String Deduplication"]
def load(p):
    ev = [json.loads(l) for l in open(p) if l.strip()]
    return ev
def slope(xs, ys):
    n = len(xs)
    if n < 3: return float("nan")
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else float("nan")
for p in sorted(glob.glob(os.path.join(D, "*.jsonl"))):
    ev = load(p); tag = os.path.basename(p)[:-6]
    jv = next((e for e in ev if e.get("ev") == "jvm-up"), {})
    corpus = next((e for e in ev if e.get("ev") == "corpus"), {})
    py = corpus.get("RssAnon", 0)
    done = next((e for e in ev if e.get("ev") == "ingest-done"), {})
    S = [e for e in ev if e.get("ev") == "s"]
    print(f"\n### {tag}\n\nengine `{jv.get('version')}`, java `{jv.get('java')}`, corpus rows {corpus.get('n')}, Python RssAnon after corpus {py} MiB, "
          f"ingest {done.get('ingest_s')} s, rows ingested {done.get('n')}; JVM args: `{' '.join(a for a in jv.get('args', []) if a.startswith('-X'))}`\n")
    if not S: print("(no samples)"); continue
    cats = [c for c in CATS if any(c in (s.get("nmt") or {}) for s in S)]
    def row(s):
        n = s.get("nmt") or {}; g = s.get("cg") or {}; b = s.get("bufs") or {}; h = s.get("heap") or {}
        tot = n.get("Total", 0); resid = g.get("anon", 0) - tot - py
        direct = b.get("direct", [0, 0, 0])[1] if isinstance(b.get("direct"), list) else 0
        return [f"{s['t']:.0f}", s["phase"], f"{s['rows']:,}", g.get("anon"), g.get("file"), g.get("shmem"), h.get("used"), h.get("committed")] + [n.get(c, "") for c in cats] + [tot, direct, resid]
    hdr = ["t s", "phase", "rows", "cg anon", "cg file", "cg shmem", "heap used", "heap commit"] + cats + ["NMT total", "direct pool used", "anon - NMT - python"]
    keep = S if len(S) <= 14 else [S[round(i * (len(S) - 1) / 13)] for i in range(14)]
    pk = max(S, key=lambda s: (s.get("cg") or {}).get("anon", 0))
    if pk not in keep: keep = sorted(keep + [pk], key=lambda s: s["t"])
    print("| " + " | ".join(hdr) + " |\n|" + "---|" * len(hdr))
    for s in keep: print("| " + " | ".join(str(x) for x in row(s)) + " |")
    I = [s for s in S if s["phase"] == "ingest" and s["rows"] > 0 and s.get("nmt") and "Total" in s["nmt"]]
    print(f"\nPeak cgroup anon {(pk.get('cg') or {}).get('anon')} MiB (peak incl. cache {max((s.get('cg') or {}).get('peak', 0) for s in S)} MiB).")
    if len(I) >= 3:
        xs = [s["rows"] / 1e6 for s in I]
        print("\nGrowth over the ingest phase, MiB per million rows (least squares), first and last value:\n")
        print("| series | MiB per M rows | first | last |\n|---|---|---|---|")
        series = {c: [s["nmt"].get(c, 0) for s in I] for c in cats}
        series["NMT total"] = [s["nmt"]["Total"] for s in I]; series["cgroup anon"] = [s["cg"]["anon"] for s in I]
        series["heap used"] = [s["heap"]["used"] for s in I]
        series["anon - NMT - python"] = [s["cg"]["anon"] - s["nmt"]["Total"] - py for s in I]
        for k, ys in series.items(): print(f"| {k} | {slope(xs, ys):.1f} | {ys[0]} | {ys[-1]} |")

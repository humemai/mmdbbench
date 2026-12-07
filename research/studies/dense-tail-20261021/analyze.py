# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# usage: python3 -I analyze.py <out-label-dir>  -> writes <dir>/TABLE.md: every number in FINDINGS.md comes from here (RESULT lines + per-query CSVs).
import csv, glob, json, os, statistics, sys

d = sys.argv[1]
res = {}
for f in sorted(glob.glob(d + "/*.log")):
    name = os.path.basename(f)[:-4]
    for l in open(f, errors="replace"):
        if "RESULT {" in l:
            try:
                res.setdefault(name, []).append(json.loads(l[l.index("RESULT {") + 7:]))
            except Exception:
                pass
out = []
out.append("## Passes (980 queries; pass 0 = 20 held-out warm-up; pass 1 = the lane's timed pass; pass 2 = 980 new queries; pass 3 = pass 1 repeated)\n")
out.append("| run | pass | p50 ms | p95 | p99 | max | p99/p50 | doc fetches | vec cache hits | pages read | page cache misses | gc count | gc ms |")
out.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for name, evs in res.items():
    for e in evs:
        if e.get("event") == "pass" and e["pass"] >= 1:
            out.append(f"| {name} | {e['pass']} | {e['p50_ms']:.3f} | {e['p95_ms']:.3f} | {e['p99_ms']:.3f} | {e['max_ms']:.2f} | {e['p99_ms']/e['p50_ms']:.2f} | {e['doc_fetch']} | {e['vec_cache_hit']} | {e['pages_read']} | {e['pgcache_miss']} | {e['gc_count']} | {e['gc_ms']} |")
out.append("\n## First queries (pass 0, the 20 held-out warm-up queries, cold)\n")
out.append("| run | first query ms | p50 of the 20 | max of the 20 | doc fetches |")
out.append("|---|---|---|---|---|")
for name, evs in res.items():
    for e in evs:
        if e.get("event") == "pass" and e["pass"] == 0:
            out.append(f"| {name} | {e['first_ms']:.2f} | {e['p50_ms']:.2f} | {e['max_ms']:.2f} | {e['doc_fetch']} |")
out.append("\n## Build / open / warm-up\n")
out.append("| run | event | seconds | detail |")
out.append("|---|---|---|---|")
for name, evs in res.items():
    for e in evs:
        if e.get("event") in ("ingest", "index", "open", "warmUp", "pretouch", "jvector_build", "disk"):
            det = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in e.items() if k not in ("event", "tag", "s")}
            out.append(f"| {name} | {e['event']} | {e.get('s', e.get('total_s', ''))} | {det} |")
out.append("\n## Tail composition of the timed passes (per-query CSV)\n")
out.append("Tail = the slowest 1% of the pass. 'with gc' = queries during which a GC ran; 'with page reads' = queries that read at least one page from disk (page cache miss).\n")
out.append("| csv | pass | tail n | tail median us | rest median us | tail median doc fetches | rest median doc fetches | tail with gc | tail with page reads | tail with eviction run | rest with eviction run | corr(us, doc fetches) |")
out.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
def corr(x, y):
    mx, my = statistics.mean(x), statistics.mean(y)
    sx = sum((a - mx) ** 2 for a in x) ** .5; sy = sum((b - my) ** 2 for b in y) ** .5
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy) if sx and sy else float("nan")
for f in sorted(glob.glob(d + "/*.csv")):
    rows = list(csv.DictReader(open(f)))
    for p in sorted({int(r["pass"]) for r in rows}):
        if p == 0: continue
        rr = [r for r in rows if int(r["pass"]) == p]
        k = max(1, len(rr) // 100)
        srt = sorted(rr, key=lambda r: -int(r["us"]))
        tail, rest = srt[:k], srt[k:]
        med = lambda s, c: statistics.median(int(r[c]) for r in s)
        out.append(f"| {os.path.basename(f)} | {p} | {k} | {med(tail,'us')} | {med(rest,'us')} | {med(tail,'dDocFetch')} | {med(rest,'dDocFetch')} | "
                   f"{sum(1 for r in tail if int(r['dGcCount'])>0)} | {sum(1 for r in tail if int(r['dPagesRead'])>0)} | {sum(1 for r in tail if int(r.get('dEvictRuns',0))>0)} | {sum(1 for r in rest if int(r.get('dEvictRuns',0))>0)} | "
                   f"{corr([int(r['us']) for r in rr],[int(r['dDocFetch']) for r in rr]):.2f} |")
open(d + "/TABLE.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))

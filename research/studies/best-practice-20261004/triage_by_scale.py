"""Per-scale variant of memo_bottlenecks.triage: compare ArcadeDB's best arm with
comparators AT THE SAME SCALE only (the stock triage pools scales)."""
import json, sys
path = sys.argv[1]
d = json.load(open(path))
out = []
for t in d['tables']:
    tid = t['id']
    for col in t.get('columns', []):
        if not any(k in col for k in ("ms", "GiB", "/s", " s")):
            continue
        low = ("ms" in col) or ("GiB" in col) or col.endswith(" s")
        scales = sorted(set(str(e.get('scale')) for e in t.get('entries', [])))
        for sc in scales:
            es = [e for e in t['entries'] if str(e.get('scale')) == sc]
            def v(e):
                m = e['metrics'].get(col)
                return None if not m or m.get('median') is None else float(m['median'])
            ov = [(v(e), e['backend']) for e in es if e.get('is_arcadedb') and v(e)]
            cv = [(v(e), e['backend']) for e in es if not e.get('is_arcadedb') and v(e)]
            if not ov or len(cv) < 2:
                continue
            bo, ob = (min(ov) if low else max(ov))
            vals = sorted(x for x, _ in cv)
            med = vals[len(vals) // 2]
            vs_med = (bo / med) if low else (med / bo)
            rank = sum(1 for x in vals if (x < bo if low else x > bo)) + 1
            out.append((vs_med, tid, col, sc, ob, bo, med, rank, len(vals) + 1))
out.sort(reverse=True)
print(d.get('arcadedb_commits'), d.get('instrument'))
for r in out[:40]:
    print("%6.1fx  %-10s %-28s %-14s %-38s ours=%-10.4g med=%-10.4g rank %d/%d" % r)

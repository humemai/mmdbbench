"""Every published (table, column, scale) cell of the OCTOBER payload
(results/web_benchmarks_next.json, pin 417314c18): ArcadeDB's best arm vs the
comparators AT THE SAME SCALE. Adapted from best-practice-20261004/
triage_by_scale.py: no top-40 cut, no 'trails' filter, best comparator added,
and JSON out for analyze.py."""
import json, sys
d = json.load(open(sys.argv[1]))
rows = []
for t in d['tables']:
    tid = t['id']
    for col in t.get('columns', []):
        if not any(k in col for k in ("ms", "GiB", "/s", " s")):
            continue
        low = ("ms" in col) or ("GiB" in col) or col.endswith(" s")
        for sc in sorted(set(str(e.get('scale')) for e in t.get('entries', []))):
            es = [e for e in t['entries'] if str(e.get('scale')) == sc]
            def v(e):
                m = (e.get('metrics') or {}).get(col)
                return None if not m or m.get('median') is None else float(m['median'])
            ov = [(v(e), e['backend']) for e in es if e.get('is_arcadedb') and v(e)]
            cv = [(v(e), e['backend']) for e in es if not e.get('is_arcadedb') and v(e)]
            if not ov or len(cv) < 2:
                continue
            bo, ob = (min(ov) if low else max(ov))
            bc, cb = (min(cv) if low else max(cv))
            vals = sorted(x for x, _ in cv)
            med = vals[len(vals) // 2]
            rows.append(dict(table=tid, column=col, scale=sc, ours_arm=ob, ours=bo,
                             all_ours={b: x for x, b in ov}, med=med, best=bc, best_arm=cb,
                             vs_med=(bo / med) if low else (med / bo),
                             vs_best=(bo / bc) if low else (bc / bo),
                             rank=sum(1 for x in vals if (x < bo if low else x > bo)) + 1, n=len(vals) + 1))
rows.sort(key=lambda r: -r['vs_med'])
print(json.dumps(dict(commits=d.get('arcadedb_commits'), instrument=d.get('instrument'), rows=rows), indent=1))

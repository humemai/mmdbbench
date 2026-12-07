"""summarize.py: markdown table of the 1M reopen probes in work/ (first search after reopen, median [min-max] of the fresh-process repeats)."""
import glob, json, os, re, statistics as st, collections
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work")
rows = collections.OrderedDict()
for f in sorted(glob.glob(os.path.join(W, "reopen-*-*-*.log"))):
    m = re.match(r"reopen-(.+)-(\w+)-(\d+)\.log$", os.path.basename(f))
    if not m: continue
    db, label, rep = m.groups(); txt = open(f, errors="replace").read()
    p = [json.loads(l[6:]) for l in txt.splitlines() if l.startswith("PROBE ")]
    if not p: continue
    rows.setdefault((db, label), []).append((p[-1], txt.count("Deleted vectors detected")))
print("| index (built by) | engine reopening it | repeats | first search after reopen, median [min-max] s | second search median s | graphLoadsFromOrdinalMap | 'Deleted vectors detected' lines |")
print("|---|---|---|---|---|---|---|")
for (db, label), v in rows.items():
    f = [x[0]["first_search_s"] for x in v]; s = [x[0]["second_search_s"] for x in v]
    print(f"| {db.rsplit('-', 1)[0]} ({db.rsplit('-', 1)[1]} engine) | {label} | {len(v)} | {st.median(f):.2f} [{min(f):.2f}-{max(f):.2f}] | {st.median(s):.3f} | {sorted(set(x[0]['graphLoadsFromOrdinalMap'] for x in v))} | {sum(x[1] for x in v)} of {len(v)} runs |")

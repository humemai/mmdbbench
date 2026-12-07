"""rerun_verdicts.py: which flagged refresh cells moved in the quiet-window re-run pass (2026-10-04 15:56Z to 17:24Z).

The re-run rows are the tagged rows of rows.jsonl, the last one per (cell, arm, rep) (so tag rerun2, the three
docs_olap_tpch1 pairs re-run after the 16:00-16:12Z page landing, replaces their disturbed tag-rerun rows). For each
cell and metric of analyze.py's SPEC, the verdict is recomputed from the re-run reps alone with analyze.py's rule
(new median / pin median; a change counts only when it exceeds both 10% and the larger arm's spread) and set beside
the original balanced verdict (verdicts_balanced.json, 3 reps per arm). A cell "moved" on a metric when the verdict
word changed (better / same / WORSE). Sub-millisecond metrics and cells with one re-run rep are marked.
Also prints, for docs_olap_tpch1, the disturbed (tag rerun) pairs beside the rerun2 pairs.
"""
import json
import os
import statistics as st
import sys

Q = os.path.dirname(os.path.abspath(__file__))
N = os.path.join(os.path.dirname(Q), "refresh-pin-vs-main-20261004")
sys.path.insert(0, N)
import analyze  # noqa: E402
from refresh_ab import row_profile  # noqa: E402

rows = [json.loads(l) for l in open(os.path.join(N, "rows.jsonl")) if l.strip()]
for r in rows:
    r["_profile"] = row_profile(r)
tagged = [r for r in rows if r.get("tag") and r.get("rc") == 0 and not r.get("error") and r["_profile"] == "balanced"]
last = {}
for r in tagged:
    last[(r["cell"], r["arm"], r["rep"])] = r
orig = {(v["cell"], v["metric"]): v for v in json.load(open(os.path.join(N, "verdicts_balanced.json")))}


def word(v):
    return v.split(" ")[0] if v else v


moved, same_cells = [], []
print("| cell | metric (published column?) | original ratio new/pin (verdict) | re-run ratio new/pin (verdict), n pin/new | moved |")
print("|---|---|---|---|---|")
for cell in analyze.SPEC:
    rr = [r for k, r in last.items() if k[0] == cell]
    if not rr:
        continue
    for label, getter, hib, tkey in analyze.SPEC[cell][1]:
        vals = {a: [analyze.get(r, getter) for r in rr if r["arm"] == a] for a in ("pin", "new")}
        vals = {a: [float(x) for x in vs if x is not None] for a, vs in vals.items()}
        if not vals["pin"] or not vals["new"]:
            continue
        mp, mn = st.median(vals["pin"]), st.median(vals["new"])
        if not mp:
            continue
        ratio = mn / mp
        few = min(len(vals["pin"]), len(vals["new"])) < 2
        sp = max(((max(v) - min(v)) / st.median(v)) if st.median(v) else 0 for v in vals.values())
        sub_ms = "ms" in label and max(mp, mn) < 1.0
        if abs(ratio - 1) <= max(0.10, sp):
            v = "same"
        else:
            v = "better" if (ratio > 1 if hib else ratio < 1) else "WORSE"
        o = orig.get((cell, label))
        ow = word(o["verdict"]) if o else None
        mv = o is not None and ow != v
        tag = (" (sub-ms)" if sub_ms else "") + (" (n=1, no spread)" if few else "")
        line = (f"| {cell} | {label}{' [pub]' if tkey else ''} | "
                f"{o['ratio']:.2f} ({o['verdict']}) | " if o else f"| {cell} | {label} | n/a | ")
        line += f"{ratio:.2f} ({v}{tag}), {len(vals['pin'])}/{len(vals['new'])} | {'MOVED' if mv else ''} |"
        print(line)
        if mv:
            moved.append((cell, label, o["ratio"], o["verdict"], ratio, v + tag, bool(tkey)))
print("\n## Verdicts that changed\n")
for m in moved:
    print(f"- {m[0]}: {m[1]}{' [published column]' if m[6] else ''}: {m[2]:.2f} ({m[3]}) -> {m[4]:.2f} ({m[5]})")
print("\n## docs_olap_tpch1: disturbed (tag rerun, 16:00-16:12Z page landing) vs rerun2, new/pin per pair\n")
for label, getter, hib, tkey in analyze.SPEC["docs_olap_tpch1"][1]:
    out = []
    for tag in ("rerun", "rerun2"):
        rs = {(r["arm"], r["rep"]): r for r in tagged if r["cell"] == "docs_olap_tpch1" and r.get("tag") == tag}
        ps = []
        for rep in (1, 2, 3):
            p, n = rs.get(("pin", rep)), rs.get(("new", rep))
            if p and n:
                a, b = analyze.get(p, getter), analyze.get(n, getter)
                ps.append(f"{b / a:.2f}" if a and b is not None else "n/a")
        out.append(", ".join(ps))
    print(f"- {label}: disturbed {out[0]} | rerun2 {out[1]}")

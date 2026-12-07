#!/usr/bin/env python3
"""score.py OUTDIR: read every OUTDIR/*.log (RESULT {json} lines), print the tables and apply the decision rule of README.md. Stdlib only.
Tables per cell: recall@10 per (engine, arm, rerank) x efSearch; sizes and memory per arm. Then: (1) harness check, (2) candidates for the timed stage, (3) PRODUCT vs standalone jvector PQ."""
import glob, json, os, sys, collections

out = sys.argv[1]
rows = []
for f in sorted(glob.glob(os.path.join(out, "*.log"))):
    for l in open(f):
        if l.startswith("RESULT {"):
            try: rows.append(json.loads(l[7:]))
            except ValueError: print("BAD RESULT line in", f, file=sys.stderr)
if not rows: sys.exit("no RESULT lines in " + out)
EF_COLS = [0, 20, 50, 100, 200, 400]
cells = sorted({(r["dataset"], r["n"]) for r in rows}, key=lambda c: (c[0], c[1]))
name = lambda r: r["arm"] if r["engine"] == "jvector" else r["arm"]
key = lambda r: (r["engine"], r["arm"], r.get("rerank"))
RECALL = collections.defaultdict(dict)    # (cell) -> key -> {ef: recall}
MEM = collections.defaultdict(dict)       # (cell) -> (engine, arm) -> merged dict
for r in rows:
    c = (r["dataset"], r["n"])
    if r.get("phase") == "query": RECALL[c].setdefault(key(r), {})[r["ef"]] = r["recall10"]
    elif r.get("phase") in ("build", "mem"): MEM[c].setdefault((r["engine"], r["arm"]), {}).update({k: v for k, v in r.items() if k not in ("phase",)} | ({"build_phase_s": r.get("build_s") or r.get("build_graph_now_s")} if r["phase"] == "build" else {}))
mb = lambda b: f"{b / 1048576:.1f}" if isinstance(b, (int, float)) else "-"
for c in cells:
    print(f"\n## {c[0]} n={c[1]}: recall@10 vs exact fp32 (columns = efSearch; 0 = unset, the engine's default beam)")
    print("| engine | arm | rerank | " + " | ".join("default" if e == 0 else str(e) for e in EF_COLS) + " |"); print("|---|---|---|" + "---|" * len(EF_COLS))
    for k in sorted(RECALL[c], key=lambda k: (k[0], k[1], -1 if k[2] is None else k[2])):
        print(f"| {k[0]} | {k[1]} | {'-' if k[2] is None else k[2]} | " + " | ".join(f"{RECALL[c][k].get(e, float('nan')):.3f}" if e in RECALL[c][k] else "-" for e in EF_COLS) + " |")
    print(f"\n## {c[0]} n={c[1]}: size and memory (MiB; build seconds are information only, untimed)")
    print("| engine | arm | index/graph files | codes (jvector) | NVQ vectors | fp32 vectors | heap after GC | VmHWM | build s |"); print("|---|---|---|---|---|---|---|---|---|")
    for k in sorted(MEM[c]):
        m = MEM[c][k]; files = m.get("files") or {}
        idx = sum(v for e, v in files.items() if "vec" in e or "idx" in e) if files else m.get("graph_bytes")
        print(f"| {k[0]} | {k[1]} | {mb(idx) if files else mb(m.get('graph_bytes'))} (db total {mb(m.get('db_bytes'))}) | {mb(m.get('codes_bytes'))} | {mb(m.get('nvq_bytes'))} | {mb(m.get('fp32_bytes'))} | {m.get('heap_used_gc_mb', '-')} | {m.get('vmhwm_mb', m.get('vmhwm_mb', '-'))} | {m.get('build_phase_s', '-')} |")


def best(c, k):   # highest recall over the explicit efSearch values and the default
    d = RECALL[c].get(k, {}); return max(d.values()) if d else None


print("\n## (1) harness check: ArcadeDB NONE vs standalone jvector FP32 (must agree within 0.02 at each efSearch, else the jvector rows are not comparable)")
for c in cells:
    a, j = RECALL[c].get(("arcadedb", "NONE", None)), RECALL[c].get(("jvector", "FP32", 0))
    if a and j:
        worst = max(abs(a[e] - j[e]) for e in a if e in j)
        print(f"- {c[0]} n={c[1]}: max |diff| = {worst:.3f} -> {'OK' if worst <= 0.02 else 'NOT COMPARABLE'}")
    else: print(f"- {c[0]} n={c[1]}: missing arm (ArcadeDB NONE: {bool(a)}, jvector FP32: {bool(j)})")

print("\n## (2) candidates for the timed stage (rule fixed in README.md before any run)")
print("rule: recall@10 >= 0.95 at some tested efSearch (<= 400) at the option's rerank setting (PRODUCT: rerank 10 = engine default; rerank 0 listed but never a candidate) in the LARGEST sift128 cell run,")
print("AND memory below fp32: ArcadeDB arms heap_used_gc_mb < 0.95 x NONE's in that cell; jvector arms codes_bytes < fp32_bytes. 'dimension-sensitive' = passes sift128 but not the largest dbpedia-openai3-1536 cell.")
print("Added 2026-10-26 (README 'Added dimensions'): the dbpedia-openai3-768 and -256 100k cells are EXTRA evidence only. The column 'added cells' says whether the option also passes there (recall >= 0.95 AND memory below fp32); it does not change the verdict.")
big = {}
for c in cells: big[c[0]] = max(big.get(c[0], 0), c[1])
def verdict(eng, arm, rr):
    res = {}
    for ds in big:
        c = (ds, big[ds]); r = best(c, (eng, arm, rr)); m = MEM[c].get((eng, arm), {}); base = MEM[c].get(("arcadedb", "NONE"), {})
        if r is None: res[ds] = None; continue
        if eng == "arcadedb": mem_ok = (m.get("heap_used_gc_mb") is not None and base.get("heap_used_gc_mb") is not None and m["heap_used_gc_mb"] < 0.95 * base["heap_used_gc_mb"])
        else: mem_ok = bool(m.get("codes_bytes") is not None and m.get("fp32_bytes") is not None and 0 < m["codes_bytes"] < m["fp32_bytes"]) or arm == "NVQ"
        res[ds] = (r, r >= 0.95, mem_ok)
    return res
ADDED = ("dbpedia-openai3-768", "dbpedia-openai3-256")      # added 2026-10-26, before any run on them: extra evidence for the dimension-sensitive flag, NOT part of the rule
print("| engine | arm | rerank | " + " | ".join(f"{ds} n={big[ds]} best recall / mem<fp32" for ds in sorted(big)) + " | verdict | added cells (extra evidence) |"); print("|---|---|---|" + "---|" * (len(big) + 2))
for k in sorted({k for c in cells for k in RECALL[c]}, key=lambda k: (k[0], k[1], -1 if k[2] is None else k[2])):
    eng, arm, rr = k
    if arm in ("NONE", "FP32"): continue
    v = verdict(eng, arm, rr); cellsfmt = []
    for ds in sorted(big): cellsfmt.append("-" if v[ds] is None else f"{v[ds][0]:.3f} / {'yes' if v[ds][2] else 'no'}")
    s = v.get("sift128")
    if s is None: verdict_s = "no sift128 data"
    elif rr == 0 and eng in ("arcadedb", "jvector") and arm.startswith(("PQ", "BQ")): verdict_s = "scores-alone, never a candidate" + (" (recall>=0.95)" if s[1] else "")
    elif s[1] and s[2]:
        r = v.get("dbpedia-openai3-1536"); verdict_s = "CANDIDATE" + ("" if r is None or r[1] else " (dimension-sensitive)")
    else: verdict_s = "no: " + ("recall < 0.95" if not s[1] else "memory not below fp32")
    added = "; ".join(f"{a.rsplit('-', 1)[1]}d " + ("-" if v.get(a) is None else "pass" if v[a][1] and v[a][2] else "fail (" + ("recall" if not v[a][1] else "memory") + ")") for a in ADDED if a in big)
    print(f"| {eng} | {arm} | {'-' if rr is None else rr} | " + " | ".join(cellsfmt) + f" | {verdict_s} | {added or '-'} |")

print("\n## (3) ArcadeDB PRODUCT (pinned wheel: rerank not settable) vs standalone jvector PQ at rerank 0 / 5 / 10 (same subspaces): max |recall diff| over efSearch; <= 0.02 = same behaviour")
for c in cells:
    for k in sorted(k for k in RECALL[c] if k[0] == "arcadedb" and k[1].startswith("PQ")):
        diffs = {}
        for R in (0, 5, 10):
            j = RECALL[c].get(("jvector", k[1], R))
            if j: diffs[R] = max(abs(RECALL[c][k][e] - j[e]) for e in RECALL[c][k] if e in j)
        if diffs: b = min(diffs, key=diffs.get); print(f"- {c[0]} n={c[1]} {k[1]}: " + ", ".join(f"R={R}: {d:.3f}" for R, d in sorted(diffs.items())) + f" -> closest R={b} ({'match' if diffs[b] <= 0.02 else 'DIFFERENT'})")

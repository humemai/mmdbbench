#!/usr/bin/env python3
# REMOVE WHEN: the layer-2 timed stage is decided in ../../../DECISIONS.md. Built 2026-10-26.
"""score_l2.py RESULTS.jsonl [--calib calib.tsv]: markdown tables of the layer-2 untimed screen (rows written by l2_arm.py, one JSON object per line).
Per dataset: (1) recall / size / memory per wheel x arm, (2) native-vs-JVM disagreements (same arm, same setting, |diff| > 0.02: the ENGINES differ, 26.10.2 native vs 26.11.1-SNAPSHOT JVM, so a difference is a finding to
explain, not a wheel effect), (3) PQ rerank sweep where the wheel has the option, (4) the query-vector cost, (5) the matched-recall setting for the timed stage (--calib writes calib.tsv: kind cell arm ef rerank recall reached;
cheapest = smallest single-thread sweep time of the settings with recall@10 >= 0.95, as in layer 1; ef 0 = the engine's default beam)."""
import json, sys, collections
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip().startswith("{")]
calib_out = sys.argv[sys.argv.index("--calib") + 1] if "--calib" in sys.argv else None
cells = collections.defaultdict(lambda: collections.defaultdict(dict))   # (dataset,n,dim) -> (kind, arm) -> phase -> row / query rows
for r in rows:
    c = cells[(r["dataset"], r["n"], r["dim"])][(r["kind"], r["arm"])]
    if r["phase"] == "query": c.setdefault("q", {})[(r["ef"], r.get("rerank", -1))] = r
    else: c[r["phase"]] = r
order = {"NONE": 0, "INT8": 1, "BINARY": 2}
def key(ka):
    k, a = ka; return (order.get(a, 3 + (int(a[2:]) if a.startswith("PQ") else 0)), 0 if k == "native" else 1)
def f(x, n=3): return "-" if x is None else f"{x:.{n}f}"
def mb(x): return "-" if x is None else f"{x / 1048576:.1f}"
calib = []
for (ds, n, dim), arms in sorted(cells.items()):
    print(f"\n## {ds}-{n} (dim {dim})\n")
    print("| wheel | engine | arm | recall@10 default beam | recall@10 ef100 | recall@1 ef100 | best ef >= 0.95 | load s | create s | graph s | index MB | db MB | build peak RSS MB | steady RSS MB | heap GC MB |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (k, a) in sorted(arms, key=key):
        c = arms[(k, a)]; b = c.get("build", {}); m = c.get("mem", {}); q = c.get("q", {})
        base = {ef: v for (ef, rr), v in q.items() if rr == -1}
        ok = [ef for ef in sorted(base, key=lambda e: (e == 0, e)) if base[ef]["recall10"] >= 0.95]
        first = min([e for e in ok if e], default=None); bestok = "default" if 0 in ok else (str(first) if first else "never")
        g = b.get("build_graph_now_s") if b.get("build_graph_now_s") is not None else b.get("graph_first_query_s")
        print(f"| {k} | {b.get('engine', m.get('engine', '?'))} | {a} | {f(base.get(0, {}).get('recall10'))} | {f(base.get(100, {}).get('recall10'))} | {f(base.get(100, {}).get('recall1'))} | {bestok} | {f(b.get('load_s'), 1)} | {f(b.get('create_index_s'), 1)} | {f(g, 1)} | {mb(m.get('index_bytes', b.get('index_bytes')))} | {mb(m.get('db_bytes', b.get('db_bytes')))} | {b.get('peak_rss_mb', '-')} | {m.get('rss_steady_mb', '-')} | {m.get('heap_used_gc_mb', '-')} |")
        # matched-recall setting for the timed stage, over ALL swept settings (rerank included)
        cand = sorted(q.values(), key=lambda v: v["info_total_s"]); hit = [v for v in cand if v["recall10"] >= 0.95]
        if q:
            v = hit[0] if hit else max(cand, key=lambda v: v["recall10"])
            if hit and v.get("rerank", -1) != -1:   # an explicit rerank that ties with the option omitted at the same ef is the engine default: prefer omitted (sweep times are noisy)
                same = [h for h in hit if h["ef"] == v["ef"] and h.get("rerank", -1) == -1]
                if same: v = same[0]
            calib.append((k, f"{ds}-{n}", a, v["ef"], v.get("rerank", -1), v["recall10"], bool(hit)))
    print("\nNative vs JVM (engines differ), settings where the same arm differs by more than 0.02 recall@10 (rerank unset):\n")
    lines = []
    for a in sorted({a for (_, a) in arms}, key=lambda a: key(("n", a))):
        qn = arms.get(("native", a), {}).get("q", {}); qj = arms.get(("jvm", a), {}).get("q", {})
        for (ef, rr), v in sorted(qn.items()):
            if rr == -1 and (ef, rr) in qj and abs(v["recall10"] - qj[(ef, rr)]["recall10"]) > 0.02:
                lines.append(f"- {a} ef {ef}: native {v['recall10']:.3f}, JVM {qj[(ef, rr)]['recall10']:.3f}")
    print("\n".join(lines) if lines else "- none")
    rr_rows = [(k, a, c) for (k, a), c in sorted(arms.items(), key=lambda x: key(x[0])) if any(rr != -1 for (_, rr) in c.get("q", {}))]
    if rr_rows:
        print("\nPQ rerank sweep (recall@10 at ef 100, then at the default beam), JVM wheel only if the option exists there:\n")
        print("| wheel | arm | rerank unset | " + " | ".join(f"rerank {r}" for r in (0, 5, 10)) + " |\n|---|---|---|---|---|---|")
        for k, a, c in rr_rows:
            q = c["q"]; print(f"| {k} | {a} | " + " | ".join(f"{f(q.get((100, r), {}).get('recall10'))} / {f(q.get((0, r), {}).get('recall10'))}" for r in (-1, 0, 5, 10)) + " |")
    qv = [(k, a, c["qvec"]) for (k, a), c in sorted(arms.items(), key=lambda x: key(x[0])) if "qvec" in c][:2]
    if qv:
        print("\nQuery-vector cost (one vector of the cell's dimension, bytes the Python side hands over; encode time is information, not a timing claim):\n")
        print("| wheel | form | path | bytes | boxed objects | encode us | recall@10 ef100 |\n|---|---|---|---|---|---|---|")
        k, a, v = qv[0]
        for k, a, v in qv[:2]:
            if a != qv[0][1]: continue
            for form, r in v["forms"].items():
                print(f"| {k} | {form} | {r.get('path', r.get('error'))} | {r.get('bytes_total', '-')} | {r.get('boxed_objects', 0)} | {r.get('encode_info_us', '-')} | {r.get('recall10', '-')} |")
if calib_out:
    with open(calib_out, "w") as o:
        for t in calib: o.write("\t".join(str(x) for x in t) + "\n")

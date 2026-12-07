"""Project campaign memory and per-query time for 26.11.1 from 26.10.1 mini rows x laptop cand/ref ratios."""
import json, collections, re
S = "$BUILD_SCRATCH/rehearsal-2611/wt/benchmarks/experiments/results/"
MINI = "/tmp/claude-1000/-home-tk-repos-humemai/d25f3b4e-1242-468e-9595-fd980a510d19/scratchpad/mini_rows.jsonl"
L = lambda p: [json.loads(l) for l in open(p) if l.strip()]
cand, ref, mini = L(S + "rehearsal2611_cand_54721c49f.jsonl"), L(S + "rehearsal2611_ref_d36b4ca3a.jsonl"), L(MINI)
LARGEST = {("l2", "oltp"): "sf10", ("l2", "olap"): "sf1full", ("l1tpc", "oltp"): "tpch10", ("l1tpc", "olap"): "tpch10",
           ("l3d", "search"): "deep10m", ("l3s", "search"): "medium", ("l4", "ingest"): "ts1000",
           ("e2", "hybrid"): "e2_500k", ("e2", "atomicity"): "e2_500k", ("e4", "decomp"): "e2"}
LAPTOP_BIG = {"l2": "sf1", "l1tpc": "tpch1", "l3d": "small", "l3s": "tiny", "l4": "ts100", "e2": "e2", "e4": "e2"}
g = lambda v: float(str(v).rstrip("g")) * 1024
def k(r): return (r["lane"], r["scale"], r["workload"], r["backend"], r.get("durability_class") or "relaxed", str(r.get("gav")))
C = {k(r): r for r in cand}; R = {k(r): r for r in ref}
print("== memory: mini 26.10.1 peak_anon at the largest tier x laptop cand/ref ratio ==")
for (lane, wl), big in LARGEST.items():
    for m in mini:
        if m["lane"] != lane or m["workload"] != wl or m["scale"] != big or m["rep"] != 1 or "arcadedb" not in m["backend"]:
            continue
        ls = LAPTOP_BIG[lane] if not (lane == "l2" and wl == "olap") else "sf1full"
        kk = (lane, ls, wl, m["backend"], m.get("durability_class") or "relaxed", str(m.get("gav")))
        c, r = C.get(kk), R.get(kk)
        if not (c and r and m.get("peak_anon_mib_sum")):
            print(lane, wl, big, m["backend"], m.get("durability_class"), "no laptop pair"); continue
        f = "server_peak_anon_mib" if m.get("server_mem_cap") else "peak_anon_mib_sum"
        if not (c.get(f) and r.get(f)): f = "peak_anon_mib_sum"
        ratio = c[f] / r[f]
        proj = m[f] * ratio; cap = g(m.get("server_mem_cap") or m["mem_cap"])
        print(f"{lane:5} {wl:9} {big:8} {m['backend']:30} {str(m.get('durability_class')):8} gav={m.get('gav')} mini={m[f]:.0f} ratio={ratio:.2f} proj={proj:.0f} cap={cap:.0f} {proj/cap:.0%}{'  FLAG' if proj/cap > 0.8 else ''}")
print("\n== time: mini 26.10.1 per-query total at the largest tier x laptop cand/ref p50 ratio, against the budget ==")
for (lane, wl), big in LARGEST.items():
    for m in mini:
        if m["lane"] != lane or m["workload"] != wl or m["scale"] != big or m["rep"] != 1 or "arcadedb" not in m["backend"]:
            continue
        ls = LAPTOP_BIG[lane] if not (lane == "l2" and wl == "olap") else "sf1full"
        kk = (lane, ls, wl, m["backend"], m.get("durability_class") or "relaxed", str(m.get("gav")))
        c, r = C.get(kk), R.get(kk)
        for b in [x for x in m if x.endswith("_budget_s")]:
            q = b[:-9]
            p50 = m.get(q + "_p50_ms"); it = m.get(q + "_iters") or 0
            el = m.get(q + "_elapsed_s")
            tot = el if el is not None else (p50 * it / 1000 if p50 and it else None)
            if tot is None: continue
            ratio = 1.0
            if c and r:
                for suf in ("_p50_ms", "_elapsed_s"):
                    if isinstance(c.get(q + suf), (int, float)) and isinstance(r.get(q + suf), (int, float)) and r[q + suf] > 0:
                        ratio = c[q + suf] / r[q + suf]; break
            proj = tot * ratio
            if proj > 0.8 * m[b] or m.get(q + "_censored"):
                print(f"{lane} {wl} {big} {m['backend']} gav={m.get('gav')} {q}: mini={tot:.0f}s ratio={ratio:.2f} proj={proj:.0f}s budget={m[b]:.0f}s censored_26101={m.get(q+'_censored')}{'  FLAG' if proj > m[b] and not m.get(q+'_censored') else ''}")

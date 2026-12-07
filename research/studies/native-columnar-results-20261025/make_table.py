#!/usr/bin/env python3
"""Tables from out/col_*_r*.json, out/dig_*.json, out/pytest_exit.log (stdout, markdown). UNTIMED, indicative."""
import glob, json, statistics as st
def L(arm): return [json.load(open(f)) for f in sorted(glob.glob(f"out/col_{arm}_r[0-9].json"))]
arms = {"JSON (COLRES=0)": L("off"), "columns, min 16 rows (default)": L("on"), "columns, min 1 row": L("on1")}
QS = ["pt_sql_rec", "pt_sql_scalar", "pt_cypher", "hop2_cypher", "agg_sql", "wide10k_proj", "wide10k_star", "wide100k_proj"]
print("### Warm query, microseconds (mean of runs). wall = pass A; engine = pass C; fetch = foreign calls (+ string_at / buffer view, free); py decode = text or column decode; other = the rest of pass B\n")
print("| query | arm | runs | wall A | engine C | fetch | py decode | other | reply KB | frames | json batches | A vs JSON |"); print("|---|---|---|---|---|---|---|---|---|---|---|---|")
base = {}
for q in QS:
    for arm, runs in arms.items():
        if not runs or q not in runs[0]["queries"]: continue
        m = lambda f: st.fmean(f(r["queries"][q]) for r in runs)
        b = lambda k: m(lambda x: x["B"].get(k, 0.0))
        col = b("col_total") > 0
        if col: fetch = b("col_total") - b("col_decode") - b("col_loads"); dec = b("col_decode") + b("col_loads")
        else: fetch = b("ffi_exec") + b("ffi_next") + b("string_at") + b("tail") + b("free") + b("decode"); dec = b("loads")
        wallB = m(lambda x: x["B_us_mean"]); other = wallB - fetch - dec; A = m(lambda x: x["A_us_mean"])
        if arm.startswith("JSON"): base[q] = A
        fr = m(lambda x: x.get("col_frames", 0)); js = m(lambda x: x.get("col_json", 0))
        print(f"| {q} | {arm} | {len(runs)} | {A:,.1f} | {m(lambda x: x['C_us_mean']):,.1f} | {fetch:,.1f} | {dec:,.1f} | {other:,.1f} | {b('reply_bytes') / 1024:,.1f} | {fr:,.0f} | {js:,.0f} | {A / base[q] * 100:.0f}% |" if q in base else "")
print("\n### sha256 of decoded rows (first 20 hex): JVM wheel vs the native library in each reply mode\n")
try:
    N = json.load(open("out/dig_native.json")); J = json.load(open("out/dig_jvm.json"))
    print("| query | rows | jvm | native json | native cols (min 1) | native default | all equal |"); print("|---|---|---|---|---|---|---|")
    for q in J:
        if q.startswith("_"): continue
        hs = [J[q]["jvm"]["sha256"], N[q]["json"]["sha256"], N[q]["cols"]["sha256"], N[q]["default"]["sha256"]]
        print(f"| {q} | {J[q]['jvm']['rows']} | " + " | ".join(hs) + f" | {'yes' if len(set(hs)) == 1 else 'NO'} |")
    for q in N:
        if not q.startswith("_") and q not in J:
            hs = [N[q][m]["sha256"] for m in ("json", "cols", "default")]
            print(f"| {q} (native modes only: the exact record-id text) | {N[q]['json']['rows']} | - | " + " | ".join(hs) + f" | {'yes' if len(set(hs)) == 1 else 'NO'} |")
    print(f"\nreplies through the columnar entry points in the digest process: {N.get('_counts')}")
except Exception as e:
    print(f"(digest tables missing: {e})")
print("\n### pytest on the new image\n"); print(open("out/pytest_exit.log").read() if glob.glob("out/pytest_exit.log") else "(not run)")

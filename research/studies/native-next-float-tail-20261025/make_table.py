#!/usr/bin/env python3
"""Tables from out/nr1_*.json and out/dig_*.json (stdout, markdown). UNTIMED."""
import glob, json, statistics as st
def L(arm): return [json.load(open(f)) for f in sorted(glob.glob(f"out/nr1_{arm}_r[0-9].json"))]
arms = {"unmodified wheel": L("before"), "new image, NEXT_BIN=0 (text)": L("off"), "new image, NEXT_BIN on (tail)": L("on")}
print("### Wide SELECT with a 32-float vector, microseconds per warm query (mean of runs; pass B stage clocks)\n")
print("| query | arm | runs | wall A | wall B | foreign calls (exec + next) | string_at + tail + decode | json.loads (hook) | reply KB | of which float tail KB | loads isolated (E) | columnar floor (E) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for q in ("wide10k_proj", "wide100k_proj"):
    for arm, runs in arms.items():
        if not runs: continue
        m = lambda f: st.fmean(f(r["queries"][q]) for r in runs)
        b = lambda k: m(lambda x: x["B"].get(k, 0.0))
        print(f"| {q} | {arm} | {len(runs)} | {m(lambda x: x['A_us_mean']):,.0f} | {m(lambda x: x['B_us_mean']):,.0f} | {b('ffi_exec') + b('ffi_next'):,.0f} | {b('string_at') + b('tail') + b('decode'):,.0f} | {b('loads'):,.0f} | {b('reply_bytes') / 1024:,.0f} | {b('float_tail_bytes') / 1024:,.0f} | {m(lambda x: x['E_hook_us']):,.0f} | {m(lambda x: x['E_floor_us']):,.0f} |")
print("\n### sha256 of decoded rows (first 20 hex), floats compared as the 8 bytes of the double\n")
D = {n: json.load(open(f"out/dig_{n}.json")) for n in ("before", "off", "on", "jvm") if glob.glob(f"out/dig_{n}.json")}
print("| query | rows | " + " | ".join(D) + " | all equal |"); print("|---|---|" + "---|" * (len(D) + 1))
for q in next(iter(D.values())):
    hs = [D[n][q]["sha256"] for n in D]
    print(f"| {q} | {next(iter(D.values()))[q]['rows']} | " + " | ".join(hs) + f" | {'yes' if len(set(hs)) == 1 else 'NO'} |")

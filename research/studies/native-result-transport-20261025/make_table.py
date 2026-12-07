#!/usr/bin/env python3
"""Tables for README.md from out/*.json. usage: make_table.py  (stdout: markdown)"""
import glob, json, statistics as st

def load(pat):
    return [json.load(open(f)) for f in sorted(glob.glob(pat))]

before, loop, bulk = load("out/before_r[0-9].json"), load("out/after_loop_r[0-9].json"), load("out/after_bulk_r[0-9].json")
bdig = load("out/before_digest.json")
names = list(before[0]["queries"]) if before else list(loop[0]["queries"])

def mean(runs, name, f):
    return st.fmean(f(r["queries"][name]) for r in runs)

def stages(runs, name):
    """Per-iteration microseconds of one query, mean over runs (pass B of the instrumented image, or of the unmodified wheel)."""
    out = {}
    out["total"] = mean(runs, name, lambda q: q["B_us_mean"])
    out["A"] = mean(runs, name, lambda q: q["A_us_mean"])
    out["C"] = mean(runs, name, lambda q: q["C_us_mean"])
    b = lambda k: mean(runs, name, lambda q: q["B"].get(k, 0.0))
    out["ffi"] = b("ffi_exec") + b("ffi_next")
    out["string_at"], out["tail"], out["decode"], out["loads"], out["free"] = b("string_at"), b("tail"), b("decode"), b("loads"), b("free")
    o = lambda k: mean(runs, name, lambda q: q["B"].get("diag_out_us", {}).get(k, float("nan")))
    out["getbytes"], out["copy"], out["encode_oi"] = o("getbytes") / 1000 * 1000 if False else o("getbytes"), o("copy"), o("encode")
    out["bytes"] = b("reply_bytes")
    out["floor"] = mean(runs, name, lambda q: q["E_floor_us"]) if "E_floor_us" in runs[0]["queries"][name] else float("nan")
    out["E_hook"] = mean(runs, name, lambda q: q["E_hook_us"]) if "E_hook_us" in runs[0]["queries"][name] else float("nan")
    out["E_plain"] = mean(runs, name, lambda q: q["E_plain_us"]) if "E_plain_us" in runs[0]["queries"][name] else float("nan")
    out["rows"] = runs[0]["queries"][name]["rows"]
    return out

def f(x, d=1):
    return "n/a" if x != x else (f"{x:,.{d}f}")

def pct(x, tot):
    return "n/a" if x != x else f"{100 * x / tot:.0f}%"

print("### Per-query split, native wheel as shipped (old byte-loop copy), warm, microseconds per query (mean of runs)\n")
print("`engine` = pass C (crossing + args + parse + plan + execute + row pull, nothing encoded); `encode` = ffi total - engine - getBytes - copy (derived; includes the extra `arcadedb_n_next` crossings); `getBytes` and `copy` (malloc + byte loop) from `out_timers_ns`; `py JSON` = string_at + float-tail slice + utf-8 decode + `json.loads` with the wheel's object_hook; `other` = arcadedb_free, ctypes call overhead, result dicts, harness.\n")
print("| query | rows | reply KB | wall us | engine | encode | getBytes | copy | py JSON | other | A (share) | B (share) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
verdict = {}
for n in names:
    s = stages(loop, n)
    enc = max(0.0, s["ffi"] - s["C"] - s["getbytes"] - s["copy"])
    py = s["string_at"] + s["tail"] + s["decode"] + s["loads"]
    other = s["total"] - (s["C"] + enc + s["getbytes"] + s["copy"] + py)
    A = enc + s["getbytes"] + s["copy"] + py
    Bm = enc + s["getbytes"] + s["tail"] + s["decode"] + max(0.0, s["loads"] - s["floor"])
    verdict[n] = (A / s["total"], Bm / s["total"])
    print(f"| {n} | {s['rows']} | {s['bytes'] / 1024:,.1f} | {f(s['total'])} | {f(s['C'])} ({pct(s['C'], s['total'])}) | {f(enc)} ({pct(enc, s['total'])}) | {f(s['getbytes'], 2)} ({pct(s['getbytes'], s['total'])}) | {f(s['copy'], 2)} ({pct(s['copy'], s['total'])}) | {f(py)} ({pct(py, s['total'])}) | {f(other)} ({pct(other, s['total'])}) | {100 * A / s['total']:.0f}% | {100 * Bm / s['total']:.0f}% |")

print("\n### Python decode in isolation (pass E, captured replies) and the columnar floor, microseconds per query\n")
print("| query | codec.loads (hook) | plain json.loads | columnar floor | in-flight `loads` (pass B) | hook cost | avoidable decode (loads - floor) |")
print("|---|---|---|---|---|---|---|")
for n in names:
    s = stages(loop, n)
    print(f"| {n} | {f(s['E_hook'])} | {f(s['E_plain'])} | {f(s['floor'])} | {f(s['loads'])} | {f(s['E_hook'] - s['E_plain'])} | {f(s['loads'] - s['floor'])} |")

print("\n### Rule (A = brief's metric, B = floor-adjusted; BUILD per class if both >= 25%)\n")
print("| query | A | B | verdict |")
print("|---|---|---|---|")
for n, (A, Bm) in verdict.items():
    v = "BUILD" if A >= .25 and Bm >= .25 else "borderline, no build" if A >= .25 else "no build"
    print(f"| {n} | {100 * A:.0f}% | {100 * Bm:.0f}% | {v} |")

print("\n### The copy loop: old byte loop vs bulk copy in the same instrumented image (per query us; mean of runs)\n")
print("| query | reply KB | copy loop us | copy bulk us | saved us | loop ns/B | bulk ns/B | getBytes us | wall A loop | wall A bulk | wall A unmodified wheel | digest equal |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|")
for n in names:
    L, Bk = stages(loop, n), stages(bulk, n)
    U = mean(before, n, lambda q: q["A_us_mean"]) if before else float("nan")
    dg = {r["queries"][n]["digest"] for r in loop + bulk + bdig}
    byt = max(L["bytes"], 1)
    print(f"| {n} | {L['bytes'] / 1024:,.1f} | {f(L['copy'], 2)} | {f(Bk['copy'], 2)} | {f(L['copy'] - Bk['copy'], 2)} | {1000 * L['copy'] / byt:.2f} | {1000 * Bk['copy'] / byt:.2f} | {f(L['getbytes'], 2)} | {f(L['A'])} | {f(Bk['A'])} | {f(U)} | {'yes' if len(dg) == 1 else 'NO ' + ','.join(sorted(dg))} |")
print(f"\nRuns: unmodified wheel {len(before)}, instrumented loop {len(loop)}, instrumented bulk {len(bulk)}, digest-only unmodified {len(bdig)}.")

#!/usr/bin/env python3
"""Results tables for README.md from out/*.json + out/*.gcsum (+ packcost.json). Mean over the replicates present (r1, r2). usage: make_table.py [OUTDIR]"""
import glob, json, os, re, statistics as st, sys
A = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[1] if len(sys.argv) > 1 else f"{A}/out"
arms = {}
for f in sorted(glob.glob(f"{OUT}/*-r[0-9].json")):
    tag = re.sub(r"-r\d$", "", os.path.basename(f)[:-5])
    R = json.load(open(f)); g = {}
    try: g = json.load(open(f[:-5] + ".gcsum"))
    except Exception: pass
    arms.setdefault(tag, []).append((R, g))
def m(tag, getter, default=0.0):
    v = []
    for R, g in arms.get(tag, []):
        try: v.append(getter(R, g))
        except Exception: pass
    return st.mean(v) if v else default
def spread(tag):
    v = [R["load_s"] for R, g in arms.get(tag, [])]
    return (max(v) - min(v)) / st.mean(v) * 100 if len(v) > 1 else float("nan")
T = lambda k: (lambda R, g: R["T"].get(k, 0.0)); G = lambda k: (lambda R, g: g[k])
def row(tag):
    n = len(arms.get(tag, []))
    if not n: return None
    cross = m(tag, T("cross_arcadedb_n_insert_rows")) + m(tag, T("cross_arcadedb_n_insert_cols"))
    load = m(tag, lambda R, g: R["load_s"])
    return dict(tag=tag, n=n, load=load, rate=m(tag, lambda R, g: R["rows_per_s"]), spread=spread(tag),
                rows=m(tag, T("py_tolist")) + m(tag, T("py_dict_build")), dumps=m(tag, T("py_json_dumps")), ser=m(tag, T("py_serialize_total")),
                enc=m(tag, T("py_encode_utf8")), split=m(tag, T("py_split_vectors")), cross=cross,
                pack=m(tag, T("insert_columns_call")) - m(tag, T("cross_arcadedb_n_insert_cols")) if "cols" in tag else 0.0,
                commit=m(tag, T("commit")), chunk=m(tag, T("chunk_total")), call=m(tag, T("insert_many_call")) + m(tag, T("insert_columns_call")),
                young=m(tag, G("young")), full=m(tag, G("full")), pause=m(tag, G("pause_ms")), alloc=m(tag, G("alloc_gb")), copied=m(tag, G("copied_gb")),
                rss=m(tag, lambda R, g: R["peak_rss_mb"]), bytes_=m(tag, lambda R, g: R["C"].get("cross_arcadedb_n_insert_rows_bytes", 0)),
                ok=all(R.get("ok_count") and R.get("ok_vec", True) for R, g in arms[tag]))
rows = {t: row(t) for t in arms}
lines = []; w = lines.append
w("### Native wheel: wall-clock split per arm (seconds, 1M rows unless noted; mean of `n` runs)\n")
w("`rows` = `.tolist()` + dict build; `serialize` = `json_bulk_dumps` (type-check loop + `json.dumps`, of which `dumps`); `utf8` = payload encode; `crossing call` = the whole entry-point call (crossing + in-image parse + engine insert + reply); `pack` = Python-side column packing of `insert_columns`; `commit` = commit crossings (inside `insert_many`). `other` = load - listed parts.\n")
w("| arm | n | load s | rows/s | spread % | rows | serialize | dumps | utf8 | pack | crossing call | commit | other | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |")
w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for t in [t for t in rows if t.startswith("n-")]:
    r = rows[t]; other = r["load"] - r["rows"] - r["ser"] - r["enc"] - r["pack"] - r["cross"] - (r["commit"] if r["call"] else 0)
    if "sql" in t: other = 0.0
    w(f"| {t} | {r['n']} | {r['load']:.1f} | {r['rate']:.0f} | {r['spread']:.0f} | {r['rows']:.1f} | {r['ser']:.1f} | {r['dumps']:.1f} | {r['enc']:.2f} | {r['pack']:.2f} | {r['cross']:.1f} | {r['commit']:.2f} | {other:.1f} | {r['young']:.0f} | {r['pause']/1000:.1f} | {r['alloc']:.1f} | {r['copied']:.1f} | {r['rss']:.0f} | {'ok' if r['ok'] else 'FAIL'} |")
w("\n### JVM wheels (Serial GC, `-Xmx8g`; same workload; `main` = JSON text, `branch` = PR #496: vectors binary beside the JSON, `insert_columns` typed arrays)\n")
w("| arm | n | load s | rows/s | spread % | rows | serialize | split vectors | chunk call (Java side + bridge) | commit | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |")
w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for t in [t for t in rows if t[:2] in ("j-", "b-")]:
    r = rows[t]
    w(f"| {t} | {r['n']} | {r['load']:.1f} | {r['rate']:.0f} | {r['spread']:.0f} | {r['rows']:.1f} | {r['ser']:.1f} | {r['split']:.1f} | {r['chunk'] or r['call']:.1f} | {r['commit']:.2f} | {r['young']:.0f} | {r['pause']/1000:.1f} | {r['alloc']:.1f} | {r['copied']:.1f} | {r['rss']:.0f} | {'ok' if r['ok'] else 'FAIL'} |")
cx = {t: m(t, lambda R, g: R["crossing_only_ms_per_chunk"]) for t in ("n-probe-mixed-i0", "n-probe-numvec-i0") if t in arms}
if cx:
    w("\n### Crossing alone (`[]` padded with whitespace to the average chunk; strlen + copy into the image + whitespace scan)\n")
    w("| payload | bytes per 10k-row chunk | ms per chunk | ms per 1M rows (100 chunks) |"); w("|---|---|---|---|")
    for t, v in cx.items():
        b = m(t, lambda R, g: R["crossing_probe_bytes"]); w(f"| {t[8:-3]} | {b:,.0f} | {v:.1f} | {v*100:.0f} |")
PK = os.environ.get("PACK", f"{A}/packcost.json"); pk = json.load(open(PK)) if os.path.exists(PK) else None
if pk:
    w("\n### Python-side pieces, 1M rows, best of 2-3 (`packcost.py`, no database)\n")
    w("| piece | s |"); w("|---|---|")
    for k, v in pk.items():
        if k.endswith("_s"): w(f"| {k[:-2]} | {v} |")
# ---- the rule
w("\n### The rule: JSON share on the mixed 1M-document load\n")
w("JSON proper = serialize + utf8 encode (Python) + in-image text cost P. P is the crossing-call time of the JSON arm minus that of `insert_columns` on the same numeric+vector data (`cols` arm; both run the same `set`/`save` loop in `BulkOps`). Low bound: strings add only engine cost (P from numvec); high bound: all the extra time of the mixed arm over the `cols` arm is text (P = mixed JSON call - `cols` call). Allocation and copy are in-image heap only (the GC log cannot see Python).\n")
w("| shape | wall s | serialize+utf8 s | P low s | P high s | JSON share of wall (low..high) | + row building (tolist, dict) | alloc GB | JSON alloc share (low..high) | copied GB | JSON copied share (low..high) |")
w("|---|---|---|---|---|---|---|---|---|---|---|")
verdict = {}
for i in ("1", "0"):
    mx, nv, cn = rows.get(f"n-json-mixed-i{i}"), rows.get(f"n-json-numvec-i{i}"), rows.get(f"n-cols-numvec-i{i}")
    if not (mx and nv and cn): continue
    S = mx["ser"] + mx["enc"]; Plo = max(0.0, nv["cross"] - cn["cross"]); Phi = max(0.0, mx["cross"] - cn["cross"])
    lo, hi = (S + Plo) / mx["load"] * 100, (S + Phi) / mx["load"] * 100
    ar = lambda k: (max(0.0, nv[k] - cn[k]) / mx[k] * 100, max(0.0, mx[k] - cn[k]) / mx[k] * 100)
    al, cp = ar("alloc"), ar("copied")
    verdict[i] = dict(lo=lo, hi=hi, mid=(lo + hi) / 2, S=S, Plo=Plo, Phi=Phi, alo=al[0], ahi=al[1], clo=cp[0], chi=cp[1], rows=mx["rows"], wall=mx["load"])
    w(f"| {'UNIQUE index on id' if i == '1' else 'no index'} | {mx['load']:.1f} | {S:.1f} | {Plo:.1f} | {Phi:.1f} | {lo:.0f}% .. {hi:.0f}% | +{mx['rows']/mx['load']*100:.0f}% | {mx['alloc']:.1f} | {al[0]:.0f}% .. {al[1]:.0f}% | {mx['copied']:.1f} | {cp[0]:.0f}% .. {cp[1]:.0f}% |")
json.dump(verdict, open(os.environ.get("VERDICT", f"{A}/verdict.json"), "w"), indent=1)
# ---- verdict and the bounded gain of a binary crossing
v = verdict.get("1")
if v:
    mid = dict(wall=v["mid"], alloc=(v["alo"] + v["ahi"]) / 2, copied=(v["clo"] + v["chi"]) / 2)
    fire = [k for k, x in mid.items() if x >= 25]
    w("\n### Verdict (indexed shape, midpoint of the range)\n")
    w("| measure | JSON share (midpoint) | >= 25%? |"); w("|---|---|---|")
    for k, x in mid.items(): w(f"| {k} | {x:.0f}% | {'yes' if x >= 25 else 'no'} |")
    w(f"\n**Rule: {'BUILD the prototype (' + ', '.join(fire) + ' >= 25%)' if fire else 'DO NOT build the prototype (all three below 25%)'}.**")
    mx, cn = rows["n-json-mixed-i1"], rows.get("n-cols-numvec-i1")
    if pk and cn:
        Pm = (v["Plo"] + v["Phi"]) / 2
        for label, strpack in (("ASCII blob + offsets", pk["bin_strings_ascii_join_s"]), ("per-string UTF-8", pk["bin_strings_utf8_perstring_s"])):
            pack = cn["pack"] + strpack
            gain = v["S"] + Pm - pack
            w(f"\n- Binary crossing, strings packed as {label}: saves serialize+utf8 {v['S']:.1f} s + in-image text {Pm:.1f} s (midpoint; range {v['Plo']:.1f}..{v['Phi']:.1f}) - packing {pack:.1f} s = **{gain:.1f} s of {v['wall']:.1f} s ({gain/v['wall']*100:.0f}%)**, load {v['wall']:.1f} -> {v['wall']-gain:.1f} s ({v['wall']/(v['wall']-gain):.2f}x). With the caller handing columns instead of rows it also drops row building ({v['rows']:.1f} s): {gain+v['rows']:.1f} s ({(gain+v['rows'])/v['wall']*100:.0f}%).")
        w(f"- In-image allocation: {mx['alloc']:.1f} GB -> about {mx['alloc']*(1-mid['alloc']/100):.1f} GB; copied {mx['copied']:.1f} GB -> about {mx['copied']*(1-mid['copied']/100):.1f} GB (midpoint of the range; Python-side allocation not in these logs).")
    jm, jb, jc = rows.get("j-json-mixed-i1"), rows.get("b-json-mixed-i1"), rows.get("b-cols-mixed-i1")
    if jm and jc:
        w(f"- Reference, JVM wheel, same data, indexed: JSON `main` {jm['load']:.1f} s; `branch` binary vectors {jb['load'] if jb else float('nan'):.1f} s; `branch` `insert_columns` {jc['load']:.1f} s ({jc['load']/jm['load']:.2f}x of main). Native JSON {mx['load']:.1f} s; native `insert_columns` is numeric+vector only (`n-cols-numvec-i1` {cn['load'] if cn else float('nan'):.1f} s vs `n-json-numvec-i1` {rows['n-json-numvec-i1']['load']:.1f} s).")
print("\n".join(lines))

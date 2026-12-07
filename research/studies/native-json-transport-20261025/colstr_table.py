#!/usr/bin/env python3
"""Step 3 table (columnar prototype, untimed): the c-* arms next to the dev1 n-* arms of the same shape, from out/*-r[0-9].json and *.gcsum. Mean over the replicates present. usage: colstr_table.py [OUTDIR]"""
import glob, json, os, re, statistics as st, sys
A = os.path.dirname(os.path.abspath(__file__)); OUT = sys.argv[1] if len(sys.argv) > 1 else f"{A}/out"
arms = {}
for f in sorted(glob.glob(f"{OUT}/*-r[0-9].json")):
    tag = re.sub(r"-r\d$", "", os.path.basename(f)[:-5]); R = json.load(open(f))
    try: g = json.load(open(f[:-5] + ".gcsum"))
    except Exception: g = {}
    arms.setdefault(tag, []).append((R, g))
def m(tag, fn):
    v = []
    for R, g in arms.get(tag, []):
        try: v.append(fn(R, g))
        except Exception: pass
    return st.mean(v) if v else 0.0
T = lambda *ks: (lambda R, g: sum(R["T"].get(k, 0.0) for k in ks))
def line(tag):
    n = len(arms[tag]); load = m(tag, lambda R, g: R["load_s"]); loads = [R["load_s"] for R, g in arms[tag]]
    sp = (max(loads) - min(loads)) / st.mean(loads) * 100 if n > 1 else float("nan")
    cross = m(tag, T("cross_arcadedb_n_insert_rows", "cross_arcadedb_n_insert_cols", "cross_arcadedb_n_insert_colp"))
    rows = m(tag, T("py_tolist", "py_dict_build")); ser = m(tag, T("py_serialize_total", "py_encode_utf8"))
    pack = m(tag, T("py_pack", "py_transpose")) + (m(tag, T("insert_columns_call")) - cross if "cols" in tag and not any("py_pack" in R["T"] for R, g in arms[tag]) else 0.0)
    commit = m(tag, T("commit")); ok = all(R.get("ok_count") and R.get("ok_vec", True) and R.get("ok_str", True) for R, g in arms[tag])
    other = load - rows - ser - pack - cross - (commit if "insert_many_call" in arms[tag][0][0]["T"] else 0)
    G = lambda k: m(tag, lambda R, g: g[k])
    return (f"| {tag} | {n} | {load:.1f} | {m(tag, lambda R, g: R['rows_per_s']):.0f} | {sp:.0f} | {rows:.1f} | {ser:.1f} | {pack:.2f} | {cross:.1f} | {commit:.2f} | {other:.1f} | {G('young'):.0f} | {G('pause_ms')/1000:.1f} | {G('alloc_gb'):.1f} | {G('copied_gb'):.1f} | {m(tag, lambda R, g: R['peak_rss_mb']):.0f} | {'ok' if ok else 'CHECK FAILED'} |")
out = ["| arm | n | load s | rows/s | spread % | rows (tolist, dict) | serialize+utf8 | pack (transpose, layout) | crossing call | commit | other | young GCs | GC pause s | alloc GB | copied GB | RSS MB | checks |", "|" + "---|" * 17]
order = ["n-json-mixed-i0", "c-json-mixed-i0", "c-rows-mixed-i0", "c-cols-mixed-i0", "n-json-mixed-i1", "c-json-mixed-i1", "c-rows-mixed-i1", "c-cols-mixed-i1", "n-cols-numvec-i1", "c-cols-numvec-i1"]
out += [line(t) for t in order if t in arms]
def L(t): return m(t, lambda R, g: R["load_s"])
sp = []
for shape in ("i0", "i1"):
    ref, ctl = f"n-json-mixed-{shape}", f"c-json-mixed-{shape}"
    for new in (f"c-rows-mixed-{shape}", f"c-cols-mixed-{shape}"):
        if ref in arms and new in arms:
            sp.append(f"- {new}: {L(new):.1f} s against {L(ref):.1f} s for the dev1 JSON arm ({L(new)/L(ref):.2f}x of dev1" + (f"; {L(new)/L(ctl):.2f}x of the JSON control inside the prototype image, {L(ctl):.1f} s" if ctl in arms else "") + f"); in-image allocation {m(new, lambda R, g: g['alloc_gb']):.1f} GB against {m(ref, lambda R, g: g['alloc_gb']):.1f} GB, copied {m(new, lambda R, g: g['copied_gb']):.1f} GB against {m(ref, lambda R, g: g['copied_gb']):.1f} GB.")
print("\n".join(out + [""] + sp))

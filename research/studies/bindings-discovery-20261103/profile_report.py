#!/usr/bin/env python3
"""REMOVE WHEN: the discovery pass D-2/D-3 (BACKLOG-bindings.md, "Discovery pass") has run twice and its findings are rows in the backlog.
profile_report.py OUT_DIR: reads what profile_paths.py wrote (<kind>.<path>.main.json, .main.prof, .sample.collapsed (JVM), .sample.sample.json (native)) and writes
PROFILE-SUMMARY.md and profile-summary.tsv, generated, never typed. Per (wheel, path): operation time (unwrapped median), crossings per operation, then where the time goes:
  cProfile  : tottime by category. boundary = the foreign call itself (native: arcadedb/_native/lib.py functions exec_query/call/call_bin/cmd/close_rs/flush_closes, which hold the ctypes call, i.e.
              Java time + crossing; JVM: not separable, JPype calls are booked to their Python caller), json, numpy, python-glue (the rest of arcadedb/*), other.
  asprof    : (JVM) CPU samples of the Python-driven threads by category: engine (com/arcadedb outside com/arcadedb/python, jvector), java-glue (com/arcadedb/python), python-jpype (CPython/JPype C frames), jvm-lib, gc, jit.
  sampler   : (native) the glue's Java sampler, self frames by category (same categories as bindings-profile-20261025/summarize.py).
  timers    : (native) share of the counted loop spent inside the ctypes entry points (engine + crossing) and in string_at; the rest is Python glue.
Flags use the hot-spot rule of bindings-profile-20261025/README.md, thresholds unchanged: Python-side glue >= 10% of cProfile tottime (T_PYSIDE); JVM crossing/transport (python-jpype + java-glue) >= 15% of
the Python-driven samples, native sampler glue >= 15% or Python glue by timers >= 15% (T_XPORT). Two different instruments flagging one (wheel, path) = STUDY; one = WATCH. A STUDY is a candidate for a
backlog row after the checks of that README (size, ceiling 1/(1-share), not answered); nothing here is a speed claim. Stdlib only."""
import collections
import glob
import json
import os
import pstats
import re
import sys

OUT = sys.argv[1]
T_PYSIDE, T_XPORT = 0.10, 0.15
BOUNDARY_FUNCS = {"exec_query", "call", "call_bin", "cmd", "close_rs", "flush_closes", "call_void", "alloc"}
# copied from bindings-profile-20261025/summarize.py (that file runs on import): same categories so the two passes compare
PYFR = re.compile(r"^(_?Py|JP|_jpype|_Py_|list_|dict_|unicode|long_|float_|tuple|type_|object_|method|func|cfunction|slot_|vectorcall|_PyObject|PyObject|Python)")


def collapsed(path):
    cat_all, cat_py, leaf = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for line in open(path, errors="replace"):
        s, _, c = line.rstrip("\n").rpartition(" ")
        if not c.isdigit():
            continue
        c = int(c)
        fr = s.split(";")
        th = re.sub(r"[ -]?\d*\s*tid=\d+", "", fr[0]).strip("[] ")
        fr = fr[1:]
        if th.startswith(("GC Thread", "G1 ", "G1", "VM Thread", "VM Periodic")):
            cat = "gc"
        elif th.startswith(("C1 Comp", "C2 Comp")):
            cat = "jit"
        elif any(f.startswith("com/arcadedb/") and not f.startswith("com/arcadedb/python/") or f.startswith("io/github/jbellis/") for f in fr):
            cat = "engine"
        elif any(f.startswith("com/arcadedb/python/") for f in fr):
            cat = "java-glue"
        elif any(PYFR.match(f) for f in fr):
            cat = "python-jpype"
        elif th.startswith("Python Reference Queue"):
            cat = "jpype-refqueue"
        elif any(f.startswith(("java/", "jdk/")) for f in fr):
            cat = "jvm-lib"
        else:
            cat = "other"
        cat_all[cat] += c
        if th in ("main", "Thread") or th.startswith(("Thread", "MainThread")):
            cat_py[cat] += c
            leaf[cat][fr[-1] if fr else "(none)"] += c
    return cat_all, cat_py, leaf


def nat_cat(f):
    if f.startswith("org.humemai.nativelib."):
        return "native-glue(json/copy)"
    if f.startswith(("com.arcadedb.", "io.github.jbellis.")):
        return "engine"
    if "genscavenge" in f or "Heap" in f and "svm" in f or "GC" in f:
        return "gc"
    if f.startswith(("java.", "jdk.", "sun.")):
        return "jvm-lib"
    return "runtime/other"


def py_cat(key, native):
    fn, _, name = key
    base = os.path.basename(fn)
    if native and fn.endswith("_native/lib.py") and name in BOUNDARY_FUNCS:
        return "boundary"
    if "json" in fn or "'json" in name or name in ("loads", "dumps", "raw_decode"):
        return "json"
    if "numpy" in fn or "numpy" in name:
        return "numpy"
    if "/arcadedb/" in fn and "_jpype" not in fn:
        return "python-glue"
    if "jpype" in fn.lower() or "_jpype" in name:
        return "jpype-python"
    return "other" if base else "other"


def short(key):
    fn, ln, name = key
    return f"{os.path.basename(fn)}:{ln}({name})" if fn != "~" else name


def pct(x):
    return f"{100 * x:.1f}%"


def jload(p):
    try:
        return json.load(open(p))
    except Exception:
        return None


runs = sorted({tuple(os.path.basename(p).split(".")[:2]) for p in glob.glob(os.path.join(OUT, "*.main.json"))})
if not runs:
    sys.exit("profile_report: no *.main.json in " + OUT)
md = ["# D-3 path profiles (generated by profile_report.py; UNTIMED, shares are directions, never a speed claim)", "",
      "| wheel | path | op us (unwrapped median) | crossings/op | cProfile python-glue / boundary / json+numpy | timers: in entry points / python glue (native) | asprof or sampler: engine / glue-crossing | flags |", "|---|---|---|---|---|---|---|---|"]
tsv = ["wheel\tpath\top_us\tcrossings_per_op\tcprof_total_s\tcprof_python_glue\tcprof_boundary\tcprof_json_numpy\ttimers_inside_share\ttimers_glue_share\tsampler_engine\tsampler_glue\tflags"]
detail = []
for kind, path in runs:
    s = jload(os.path.join(OUT, f"{kind}.{path}.main.json")) or {}
    flags = []
    # cProfile
    cats, top, tot = collections.Counter(), [], 0.0
    pf = os.path.join(OUT, f"{kind}.{path}.main.prof")
    if os.path.isfile(pf):
        st = pstats.Stats(pf)
        rows = []
        for key, (cc, nc, tt, ct, _callers) in st.stats.items():
            cats[py_cat(key, kind == "native")] += tt
            tot += tt
            rows.append((tt, nc, key))
        rows.sort(reverse=True)
        top = rows[:6]
    pg = cats["python-glue"] / tot if tot else 0.0
    bd = cats["boundary"] / tot if tot else 0.0
    jn = (cats["json"] + cats["numpy"]) / tot if tot else 0.0
    pyside = (cats["python-glue"] + cats["json"] + cats["numpy"] + cats["jpype-python"]) / tot if tot else 0.0
    if tot and pyside >= T_PYSIDE:
        flags.append(f"cprof python-side {pct(pyside)}")
    # timers (native)
    ti = tg = None
    if kind == "native" and s.get("counted_median_us"):
        c = s["counted_median_us"]
        ti = (s.get("inside_entry_points_median_us", 0) + s.get("memcpy_median_us", 0)) / c
        tg = s.get("python_glue_median_us", 0) / c
        if tg >= T_XPORT:
            flags.append(f"timers python glue {pct(tg)}")
    # sampler / asprof
    se = sg = None
    sdesc = ""
    cf = os.path.join(OUT, f"{kind}.{path}.sample.collapsed")
    sf = os.path.join(OUT, f"{kind}.{path}.sample.sample.json")
    if kind == "jvm" and os.path.isfile(cf):
        ca, cp, leaf = collapsed(cf)
        t = sum(cp.values()) or 1
        se, sg = cp["engine"] / t, (cp["python-jpype"] + cp["java-glue"]) / t
        sdesc = "; ".join(f"{k} {pct(cp[k] / t)}" for k in sorted(cp, key=cp.get, reverse=True)[:5])
        if sg >= T_XPORT:
            flags.append(f"asprof crossing {pct(sg)}")
        detail.append((kind, path, "asprof CPU samples, Python-driven threads: " + sdesc,
                       {k: [f"{f} ({n})" for f, n in leaf[k].most_common(3)] for k in ("engine", "java-glue", "python-jpype") if leaf.get(k)}))
    elif kind == "native" and os.path.isfile(sf):
        sj = jload(sf) or {}
        cs = collections.Counter()
        for f, n in sj.get("self", []):
            cs[nat_cat(f)] += n
        t = sum(cs.values()) or 1
        se, sg = cs["engine"] / t, cs["native-glue(json/copy)"] / t
        sdesc = "; ".join(f"{k} {pct(cs[k] / t)}" for k in sorted(cs, key=cs.get, reverse=True)[:5])
        if sg >= T_XPORT:
            flags.append(f"sampler native-glue {pct(sg)}")
        detail.append((kind, path, "native Java sampler (safepoint-biased) self frames: " + sdesc, {"top self": [f"{f} ({n})" for f, n in sj.get("self", [])[:5]]}))
    verdict = "STUDY candidate" if len(flags) >= 2 else ("WATCH" if flags else "")
    flagtxt = (verdict + ": " + "; ".join(flags)) if flags else "none"
    xr = s.get("crossings_median", "?")
    md.append(f"| {kind} | {path} | {s.get('unwrapped_median_us', float('nan')):.1f} | {xr} | {pct(pg)} / {pct(bd) if kind == 'native' else 'n/a (JVM)'} / {pct(jn)} | "
              f"{(pct(ti) + ' / ' + pct(tg)) if ti is not None else 'n/a (JVM)'} | {(pct(se) + ' / ' + pct(sg)) if se is not None else 'missing'} | {flagtxt} |")
    tsv.append("\t".join(str(x) for x in [kind, path, f"{s.get('unwrapped_median_us', 0):.2f}", xr, f"{tot:.4f}", f"{pg:.4f}", f"{bd:.4f}", f"{jn:.4f}",
                                         "" if ti is None else f"{ti:.4f}", "" if tg is None else f"{tg:.4f}", "" if se is None else f"{se:.4f}", "" if sg is None else f"{sg:.4f}", flagtxt]))
    detail.append((kind, path, "cProfile top self-time frames (tottime, calls): " + "; ".join(f"{short(k)} {tt * 1000:.0f} ms x{nc}" for tt, nc, k in top), {}))
    if s.get("entries_per_op"):
        detail.append((kind, path, "crossings per operation by entry: " + ", ".join(f"{k}={v}" for k, v in list(s["entries_per_op"].items())[:8]), {}))
md += ["", "## Detail per path", ""]
for kind, path, line, extra in detail:
    md.append(f"- **{kind} {path}**: {line}")
    for k, v in extra.items():
        md.append(f"  - {k}: " + "; ".join(v))
md += ["", "Ceiling reminder (README of bindings-profile-20261025): removing a whole share s of the wall gains at most 1/(1-s); at 10% that is 1.11x. A STUDY flag needs the backlog row checks before any timed study."]
open(os.path.join(OUT, "PROFILE-SUMMARY.md"), "w").write("\n".join(md) + "\n")
open(os.path.join(OUT, "profile-summary.tsv"), "w").write("\n".join(tsv) + "\n")
print(f"profile_report: {len(runs)} (wheel, path) pairs, summary {os.path.join(OUT, 'PROFILE-SUMMARY.md')}")

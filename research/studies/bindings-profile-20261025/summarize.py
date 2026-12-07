#!/usr/bin/env python3
"""REMOVE WHEN: the bindings-profile-20261025 study is finished. summarize.py OUTDIR > REPORT.md: per workload and wheel, wall per phase, GC share, where the wall goes
(crossing/transport vs engine vs GC vs JIT) from every instrument that ran, and the hot-spot screen of README.md (thresholds below = the README rule; change both or neither).
Stdlib only. UNTIMED data: shares are directions, never a speed claim."""
import collections
import glob
import json
import os
import pstats
import re
import sys

OUT = sys.argv[1]
# ---- README thresholds (the rule was written before the first run) ----
T_GC, T_XPORT_JVM, T_XPORT_NAT, T_PYSIDE, T_LEAF, T_JIT = 0.10, 0.15, 0.15, 0.10, 0.05, 0.30
WLS = ["ingest_docs", "ingest_graph", "ingest_vectors", "lookups", "cypher_2hop", "vector_search", "mixed", "coldstart"]


def jload(p):
    try:
        return json.load(open(p))
    except Exception:
        return None


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def wall_of(res):
    return sum(p["wall"] for p in res["phases"].values())


# ---- GC logs ----
NAT = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \((.+?)\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms")
JV = re.compile(r"\[(\d+\.\d+)s\]\[info\]\[gc\s*\] GC\((\d+)\) Pause (Young|Full|Remark|Cleanup)\b[^\n]*? (\d+)M->(\d+)M\((\d+)M\) (\d+\.\d+)ms")


def gc_stats(path, native):
    try:
        t = open(path, errors="replace").read()
    except Exception:
        return None
    g = {}
    if native:
        for m in NAT.finditer(t):
            g[int(m.group(2))] = ("young" if m.group(3) == "Incremental" else "full", float(m.group(7)))
    else:
        for m in JV.finditer(t):
            g[int(m.group(2))] = ({"Young": "young", "Full": "full"}.get(m.group(3), "other"), float(m.group(7)))
    return dict(gc_s=sum(v[1] for v in g.values()) / 1000, young=sum(1 for v in g.values() if v[0] == "young"), full=sum(1 for v in g.values() if v[0] == "full"),
                max_ms=max([v[1] for v in g.values()], default=0.0))


# ---- async-profiler collapsed stacks (JVM wheel) ----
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
        if th in ("main", "Thread") or th.startswith(("Thread", "MainThread")):   # 2026-10-25 amendment: leaf lists and the engine-leaf flag count the Python-driven threads only
            leaf[cat][fr[-1] if fr else "(none)"] += c
    return cat_all, cat_py, leaf


# ---- native sampler ----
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


# ---- cProfile ----
def py_cat(key):
    fn, _, name = key
    if "_jpype" in name or "_jpype" in fn or "jpype" in fn.lower() and fn.endswith(".so"):
        return "jpype-boundary(incl. Java time)"
    if "ctypes" in name or "ctypes" in fn or "string_at" in name or "_FuncPtr" in name or "CDLL" in name:
        return "ctypes-boundary(incl. native time)"
    if "json" in fn or name in ("loads", "dumps", "raw_decode", "encode", "decode") or "scanner" in fn or "'json" in name:
        return "json"
    if "arcadedb_embedded" in fn or "arcadedb_native" in fn:
        return "bindings-python"
    if "numpy" in fn or "numpy" in name:
        return "numpy"
    if "jpype" in fn.lower():
        return "jpype-python"
    return "other"


def cprof(paths):
    st = None
    for p in paths:
        try:
            s = pstats.Stats(p)
            st = s if st is None else (st.add(s) or st)
        except Exception:
            pass
    if st is None:
        return None
    cats, tot, rows = collections.Counter(), 0.0, []
    for key, (cc, nc, tt, ct, callers) in st.stats.items():
        cats[py_cat(key)] += tt
        tot += tt
        rows.append((tt, ct, nc, key))
    rows.sort(reverse=True)
    return dict(total=tot, cats=cats, top=rows[:10])


def short(key):
    fn, ln, name = key
    return f"{os.path.basename(fn)}:{ln}({name})" if fn != "~" else name


def table(rows, head):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main():
    md = ["# bindings-profile report (UNTIMED: directions only, no speed claim)", "", f"Source dir: {OUT}", ""]
    if "smoke" in os.path.basename(os.path.abspath(OUT)):
        md += ["**SMOKE RUN (size tiny): plumbing check only. JIT, warm-up and sampling noise dominate; no flag below is a finding.**", ""]
    try:
        md += ["Wheels:", "```", open(os.path.join(OUT, "WHEELS.sha256")).read().strip(), "```", ""]
    except Exception:
        pass
    flags = []   # (workload, kind, instrument, text)
    runs = {}
    for p in glob.glob(os.path.join(OUT, "*.json")):
        if p.endswith(".sample.json"):
            continue
        r = jload(p)
        if r and "phases" in r:
            runs[(r["kind"], r["workload"], r["id"].rsplit(".", 1)[1])] = r
    for wl in WLS:
        md += [f"## {wl}", ""]
        for kind in ("jvm", "native"):
            main_r = runs.get((kind, wl, "main"))
            if main_r is None:
                md += [f"### {kind}: no main-pass result", ""]
                continue
            wall = wall_of(main_r)
            md += [f"### {kind} (size {main_r['size']}, status {main_r['status']}, wall {wall:.2f} s in phases, gen {main_r['gen_s']:.2f} s, peak RSS {main_r['vmhwm_mib']:.0f} MiB)", ""]
            if main_r["status"] != "ok" or main_r["errors"]:
                md += ["Errors: " + "; ".join(f"{w}: {e}" for w, e in main_r["errors"][:3]), ""]
                flags.append((wl, kind, "run", f"robustness: workload status {main_r['status']}: {main_r['errors'][:1]}"))
            md += [table([(n, f"{p['wall']:.3f}", f"{p['cpu']:.3f}", p["ops"], f"{p['cpu'] / p['wall']:.2f}" if p["wall"] else "n/a") for n, p in main_r["phases"].items()],
                         ["phase", "wall s", "process cpu s", "ops", "cpu/wall"]), ""]
            gcp = os.path.join(OUT, f"{kind}.{wl}.main.gc.log" if kind == "jvm" else f"{kind}.{wl}.main.out")
            g = gc_stats(gcp, kind == "native")
            if g:
                share = g["gc_s"] / wall if wall else None
                md += [f"GC: {g['young']} young, {g['full']} full, pause total {g['gc_s']:.3f} s = {pct(share)} of phase wall, max pause {g['max_ms']:.1f} ms", ""]
                if share is not None and share >= T_GC:
                    flags.append((wl, kind, "gc-log", f"GC pauses {pct(share)} of wall (>= {pct(T_GC)})"))
            # --- JVM: async-profiler
            col = os.path.join(OUT, f"jvm.{wl}.main.collapsed")
            c_x = None
            if kind == "jvm" and os.path.exists(col):
                ca, cp, lf = collapsed(col)
                ta, tp = sum(ca.values()) or 1, sum(cp.values()) or 1
                md += ["async-profiler CPU samples (ctimer, 10 ms; every thread of the process):", "",
                       table([(c, ca[c], pct(ca[c] / ta), cp.get(c, 0), pct(cp.get(c, 0) / tp)) for c in sorted(ca, key=ca.get, reverse=True)], ["category", "samples", "share of all", "samples (Python-driven threads)", "share"]), ""]
                for c in ("engine", "java-glue", "python-jpype"):
                    if lf[c]:
                        md += [f"Top leaf frames, {c}: " + "; ".join(f"{f} ({n})" for f, n in lf[c].most_common(6)), ""]
                c_x = (cp.get("python-jpype", 0) + cp.get("java-glue", 0)) / tp
                if c_x >= T_XPORT_JVM and tp >= 100:
                    flags.append((wl, kind, "asprof", f"crossing/glue (python-jpype + java-glue) = {pct(c_x)} of Python-driven-thread CPU (>= {pct(T_XPORT_JVM)})"))
                if ca["jit"] / ta >= T_JIT and ta >= 300:
                    flags.append((wl, kind, "asprof", f"JIT compiler threads = {pct(ca['jit'] / ta)} of all CPU samples (>= {pct(T_JIT)}; warm-up, see jvm-aot studies)"))
                if cp.get("engine", 0) / tp >= 0.5 and lf["engine"]:
                    f, n = next(((f, n) for f, n in lf["engine"].most_common(5) if not f.endswith(".so")), lf["engine"].most_common(1)[0])
                    if n / tp >= T_LEAF and tp >= 100:
                        flags.append((wl, kind, "asprof", f"single engine leaf frame {f} = {pct(n / tp)} of Python-driven CPU (>= {pct(T_LEAF)}): upstream perf candidate, not a bindings gap"))
            elif kind == "jvm":
                md += ["async-profiler: no collapsed file (agent missing or JVM did not exit cleanly)", ""]
            # --- native: diag + sampler
            if kind == "native":
                rows, xs, xw = [], 0.0, 0.0
                for n, p in main_r["phases"].items():
                    d = p.get("diag") or {}
                    if d.get("calls"):
                        tot = sum(d.get(k, 0) for k in ("args", "json", "engine", "reply")) / 1e9
                        resid = p["wall"] - tot
                        rows.append((n, d["calls"], f"{p['wall']:.3f}", pct(d["args"] / 1e9 / p["wall"]), pct(d["json"] / 1e9 / p["wall"]), pct(d["engine"] / 1e9 / p["wall"]),
                                     pct(d["reply"] / 1e9 / p["wall"]), pct(resid / p["wall"])))
                        if resid >= 0:   # 2026-10-25 amendment: 'reply' is NOT counted (lazy result sets run the engine inside it); a negative residual = racy multi-thread counters, phase skipped
                            xs += (d["args"] + d["json"]) / 1e9 + resid
                            xw += p["wall"]
                if rows:
                    md += ["Native diag timers (arcadedb_n_diag, exec/cmd calls only; share of the phase wall; 'python+ctypes residual' = wall minus the four Java timers):", "",
                           table(rows, ["phase", "calls", "wall s", "args", "json parse", "engine", "reply (rows->JSON)", "python+ctypes residual"]), ""]
                    if xw and xs / xw >= T_XPORT_NAT:
                        flags.append((wl, kind, "diag", f"crossing/transport (args+json+python/ctypes residual; 'reply' excluded) = {pct(xs / xw)} of exec-phase wall (>= {pct(T_XPORT_NAT)})"))
            ns = runs.get((kind, wl, "nsample"))
            sj = jload(os.path.join(OUT, f"native.{wl}.nsample.sample.json")) if kind == "native" else None
            if sj and sj.get("self"):
                cs = collections.Counter()
                for f, n in sj["self"]:
                    cs[nat_cat(f)] += n
                ts = sum(cs.values()) or 1
                md += [f"Native Java sampler (safepoint-biased, {sj.get('samples')} samples, self frames):", "",
                       table([(c, cs[c], pct(cs[c] / ts)) for c in sorted(cs, key=cs.get, reverse=True)], ["category", "samples", "share"]), "",
                       "Top self frames: " + "; ".join(f"{f} ({n})" for f, n in sj["self"][:8]), ""]
                if cs["native-glue(json/copy)"] / ts >= T_XPORT_NAT and ts >= 100:
                    flags.append((wl, kind, "sampler", f"native glue (Json/NativeCodec/ArcadeNative/BulkOps) = {pct(cs['native-glue(json/copy)'] / ts)} of sampler self frames (>= {pct(T_XPORT_NAT)})"))
            # --- cProfile
            cp_paths = sorted(glob.glob(os.path.join(OUT, f"{kind}.{wl}.cprof.prof")) + glob.glob(os.path.join(OUT, f"{kind}.{wl}.cprof.t*.prof")))
            cps = cprof(cp_paths) if cp_paths else None
            if cps:
                md += [f"cProfile (separate process; Python side; data generation excluded; boundary rows include the time spent on the other side):", "",
                       table([(c, f"{v:.3f}", pct(v / cps["total"])) for c, v in cps["cats"].most_common()], ["category", "tottime s", "share"]), "",
                       "Top functions by tottime: " + "; ".join(f"{short(k)} {tt:.3f}s/{nc}" for tt, ct, nc, k in cps["top"][:8]), ""]
                pyside = sum(cps["cats"][c] for c in ("json", "numpy", "jpype-python")) / cps["total"] if cps["total"] else 0   # 2026-10-25 amendment: bindings-python tottime includes the time of the Java/native call it makes, so it is shown but not counted
                if pyside >= T_PYSIDE:
                    flags.append((wl, kind, "cprofile", f"Python-side glue (json + numpy + jpype-python; bindings-python shown but not counted) = {pct(pyside)} of profiled time (>= {pct(T_PYSIDE)})"))
        md += [""]
    md += ["## Hot-spot screen (README rule)", ""]
    by = collections.defaultdict(list)
    for wl, kind, ins, text in flags:
        key = "robustness" if ins == "run" else ("gc" if ins == "gc-log" else ("engine" if "upstream perf" in text else ("jit" if "JIT" in text else "transport")))
        by[(wl, kind, key)].append((ins, text))
    rows = []
    for (wl, kind, key), items in sorted(by.items()):
        n = len({i for i, _ in items})
        verdict = "STUDY" if (n >= 2 or key in ("robustness", "gc")) else "WATCH"
        rows.append((wl, kind, key, verdict, " | ".join(f"[{i}] {t}" for i, t in items)))
    md += [table(rows, ["workload", "wheel", "kind", "verdict", "evidence"]) if rows else "No flag fired.", "",
           "STUDY = two different instruments agree (or the flag is GC share / a failed run); WATCH = one instrument only. Rule text: README.md."]
    print("\n".join(md))


main()

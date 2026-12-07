#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/native-wheel-large-result-analysis-20261109.md.
score.py: reads the cell files of run.sh and prints (1) the table of seconds per phase, (2) the verdict by the rules written in README.md BEFORE any run. UNTIMED PROFILE: no figure here is a speed claim.
usage: score.py --results DIR [--smoke]      DIR holds cells/<label>.json (profile.py), <label>.stdout (Java GC log + PHASE markers), <label>.wrap.txt, .foreign.txt, .waited.txt
       score.py --selftest                   synthetic cells, no files from a run
--smoke: foreign load is not a reason to void a cell (the 10k smoke of test.sh checks wiring only) and no verdict is printed unless 1,000,000-row cells exist.
The rule thresholds below are the ones in README.md ("Decision rule"); change both or neither."""
import argparse
import glob
import json
import os
import re
import statistics
import sys
import tempfile

# README.md "Decision rule" thresholds (frozen before the first run)
TH_COLS = 0.20     # R1: build share of the wall at which the Python column step is worth a bindings PR (F2, F6)
TH_READ = 0.50     # R2: read share of the wall at which only a columnar frame (F1) can remove most of it
TH_PART = 0.50     # R2b: share of the read taken by one part (Java encode and copies / json.loads / Python glue)
TH_KIND = 0.75     # R3: kind1 build seconds / split build seconds at or below this: kind inference is a main share of the build
TH_PYGC = 0.10     # R4: Python collections' share of the wall, or the wall drop with gc.disable(), at or above this
TH_JGC = 0.10      # R5: Java pauses' share of read plus build, or the wall drop with -Xms256m, at or above this
TH_FIRST = 0.50    # R6: first() with a first batch of 1 over the default, at or below this
MIN_EFFECT_NOISE = 1.0   # an effect from a wall drop must also exceed this multiple of the reference cell's relative spread

NAT = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \((.+?)\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms")
SP = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\)   Eden: (\d+\.\d+)M->(\d+\.\d+)M")
PH = re.compile(r"PHASE call=(\d+|None) (\w+) (begin|end)")


def group_of(phase):
    if phase in ("query", "drain"):
        return "read"
    if phase.startswith("build"):
        return "build"
    return "free"


def parse_gc(text):
    """Java collections per (call, group) from a stdout that holds the PHASE markers and the -XX:+PrintGC lines of the same process."""
    cur = None
    gcs = {}
    for line in text.splitlines():
        m = PH.search(line)
        if m:
            cur = (int(m.group(1)), group_of(m.group(2))) if (m.group(3) == "begin" and m.group(1) != "None") else None
            continue
        m = NAT.search(line)
        if m and cur is not None:
            gcs[int(m.group(2))] = {"key": cur, "ms": float(m.group(7)), "full": m.group(3) == "Full", "eden": None}
            continue
        m = SP.search(line)
        if m and int(m.group(2)) in gcs:
            gcs[int(m.group(2))]["eden"] = float(m.group(3))
    out = {}
    for g in gcs.values():
        e = out.setdefault(g["key"][0], {}).setdefault(g["key"][1], {"young": 0, "full": 0, "ms": 0.0, "eden_max": 0.0})
        e["full" if g["full"] else "young"] += 1
        e["ms"] += g["ms"]
        if g["eden"] is not None:
            e["eden_max"] = max(e["eden_max"], g["eden"])
    return out


def med(xs):
    return statistics.median(xs) if xs else None


def spread(xs):
    m = med(xs)
    return (max(xs) - min(xs)) / m if m and len(xs) > 1 else 0.0


def load(results, smoke):
    cells = os.path.join(results, "cells")
    rows, void, failed = [], [], []
    labels = set()
    for p in glob.glob(os.path.join(cells, "*.wrap.txt")):
        labels.add(os.path.basename(p)[: -len(".wrap.txt")])
    for p in glob.glob(os.path.join(cells, "*.json")):
        labels.add(os.path.basename(p)[: -len(".json")])
    for label in sorted(labels):
        jp = os.path.join(cells, label + ".json")
        wrap = {}
        try:
            for line in open(os.path.join(cells, label + ".wrap.txt")):
                k, _, v = line.strip().partition("=")
                wrap[k] = v
        except OSError:
            pass
        if not os.path.exists(jp):
            failed.append((label, "no result file, rc=" + wrap.get("rc", "?")))
            continue
        r = json.load(open(jp))
        r["label"] = label
        why = []
        if wrap.get("rc", "0") != "0":
            why.append("rc=" + wrap["rc"])
        if r.get("cpus") != 4:
            why.append(f"cpus={r.get('cpus')}")
        if not r.get("ok", False):
            why.append("; ".join(r.get("problems", [])) or "not ok")
        fp = os.path.join(cells, label + ".foreign.txt")
        if not smoke and os.path.exists(fp) and os.path.getsize(fp) > 0:
            why.append("foreign load: " + open(fp).read().strip())
        sp = os.path.join(cells, label + ".stdout")
        r["java"] = parse_gc(open(sp, errors="replace").read()) if os.path.exists(sp) and r.get("mode") in ("jgc", "jxms") else {}
        if why:
            void.append((label, "; ".join(why)))
        else:
            rows.append(r)
    return rows, void, failed


def steady(r):
    return r["calls"][-1]


def stats(rs):
    """Medians over the repetitions of the steady (last) call of one (mode, path, rows) group."""
    if not rs:
        return None
    c = [steady(r) for r in rs]
    read = [x["t_query"] + x["t_drain"] for x in c]
    wall = [x["t_wall"] for x in c]
    e3c = [x["e3_query"]["call_s"] + x["e3_drain"]["call_s"] for x in c]
    e3l = [x["e3_query"]["loads_s"] + x["e3_drain"]["loads_s"] for x in c]
    j = {}
    jr = [r["java"].get(steady(r)["call"], {}) for r in rs]
    if any(jr):
        pause = [sum(g["ms"] for g in x.values()) / 1000.0 for x in jr]
        j = {"pause_s": med(pause), "young": med([sum(g["young"] for g in x.values()) for x in jr]), "full": med([sum(g["full"] for g in x.values()) for x in jr]),
             "eden_max": max([g["eden_max"] for x in jr for g in x.values()] or [0.0]),
             "pause_read_build_s": med([sum(g["ms"] for k, g in x.items() if k in ("read", "build")) / 1000.0 for x in jr])}
    return {"n": len(rs), "W": med(wall), "W_spread": spread(wall), "read": med(read), "build": med([x["t_build"] for x in c]), "free": med([x["t_free"] for x in c]),
            "W0": med([r["calls"][0]["t_wall"] for r in rs]), "call_s": med(e3c), "loads_s": med(e3l), "pygc_s": med([x["gc_py"]["s"] for x in c]),
            "pygc_n": med([x["gc_py"]["n"] for x in c]), "hwm": med([x["rss_mib"]["hwm"] for x in c]), "rss0": med([x["rss_mib"]["before"] for x in c]),
            "equal": [r.get("kind1_equal") for r in rs], "java": j}


def summarise(rows):
    groups = {}
    for r in rows:
        if r["mode"] in ("split", "nogc", "jgc", "jxms", "kind1"):
            groups.setdefault((r["mode"], r["path"], r["rows"]), []).append(r)
    s = {k: stats(v) for k, v in groups.items()}
    first = {}
    for r in rows:
        if r["mode"] == "first":
            d = med([b["median_ms"] for b in r["first_blocks"] if b["first_batch"] == 256])
            o = med([b["median_ms"] for b in r["first_blocks"] if b["first_batch"] == 1])
            first.setdefault(r["width"], []).append((d, o))
    fs = {w: (med([x[0] for x in v]), med([x[1] for x in v]), len(v)) for w, v in first.items()}
    cprof = {}
    for r in rows:
        if r["mode"] == "cprof":
            cprof[(r["path"], r["rows"])] = r
    return s, fs, cprof


def checksum_problems(rows):
    seen = {}
    for r in rows:
        if r["mode"] == "first":
            continue
        for c in r["calls"] if r["mode"] != "cprof" else []:
            seen.setdefault((r["path"], r["rows"]), set()).add(tuple(c["chk"]) if isinstance(c["chk"], list) else c["chk"])
        if r["mode"] == "cprof":
            seen.setdefault((r["path"], r["rows"]), set()).add(tuple(r["chk"]) if isinstance(r["chk"], list) else r["chk"])
    return [f"{k[0]} {k[1]} rows: {len(v)} different checksums" for k, v in sorted(seen.items()) if len(v) != 1]


def decide(S, path, rows):
    """The rules of README.md for one (path, rows). A missing cell gives None for the rules that need it."""
    sp = S.get(("split", path, rows))
    d = {"path": path, "rows": rows, "text": []}
    if not sp:
        return None
    w = sp["W"]
    d["S_read"], d["S_cols"], d["S_free"] = sp["read"] / w, sp["build"] / w, sp["free"] / w
    d["R1_cols"] = d["S_cols"] >= TH_COLS
    d["R2_read"] = d["S_read"] >= TH_READ
    parts = {"call_bin (Java encode, copies, ctypes)": sp["call_s"], "json.loads": sp["loads_s"], "Python glue": max(sp["read"] - sp["call_s"] - sp["loads_s"], 0.0)}
    name, val = max(parts.items(), key=lambda kv: kv[1])
    d["R2b_part"] = name if val / sp["read"] >= TH_PART else None
    d["parts"] = {k: v / sp["read"] for k, v in parts.items()}
    kd = S.get(("kind1", path, rows))
    d["R3_kind"] = None
    if kd and path != "to_dataframe":
        d["R3_kind"] = bool(kd["build"] / sp["build"] <= TH_KIND and all(e is True for e in kd["equal"]))
        d["kind_ratio"] = kd["build"] / sp["build"]
    ng = S.get(("nogc", path, rows))
    d["pygc_share"] = sp["pygc_s"] / w
    d["R4_pygc"] = None
    if ng:
        eff = (w - ng["W"]) / w
        d["nogc_effect"] = eff
        d["R4_pygc"] = bool(d["pygc_share"] >= TH_PYGC or (eff >= TH_PYGC and eff > MIN_EFFECT_NOISE * sp["W_spread"]))
    jg, jx = S.get(("jgc", path, rows)), S.get(("jxms", path, rows))
    d["R5_jgc"] = None
    if jg and jg["java"]:
        d["java_share"] = jg["java"]["pause_read_build_s"] / (jg["read"] + jg["build"])
        eff = None
        if jx:
            eff = (jg["W"] - jx["W"]) / jg["W"]
            d["xms_effect"] = eff
        d["R5_jgc"] = bool(d["java_share"] >= TH_JGC or (eff is not None and eff >= TH_JGC and eff > MIN_EFFECT_NOISE * jg["W_spread"]))
    return d


def verdict(S, fs, rows_list):
    out, codes = [], {}
    if not rows_list:
        return ["no cells: no verdict"], codes
    big = max(rows_list)
    out.append(f"VERDICT at {big} rows (rules of README.md, written before the run); {min(rows_list)} rows must agree in sign or the line says SIZE-DEPENDENT")
    paths = [p for p in ("to_arrow", "to_columns", "to_dataframe", "to_polars") if ("split", p, big) in S]
    for p in paths:
        d = decide(S, p, big)
        small = decide(S, p, min(rows_list)) if min(rows_list) != big else None
        line = f"{p}: read {d['S_read']:.2f} of wall, build {d['S_cols']:.2f}, free {d['S_free']:.2f}"
        if d["S_read"] >= TH_READ:
            dom = "READ (C1/C3: JSON drain) dominates"
        elif d["S_cols"] >= TH_READ:
            dom = "BUILD (C2: Python column step) dominates"
        else:
            dom = "no phase reaches half"
        out.append(f"{line}; {dom}")
        flags = [("R1 build >= 0.20 of wall: bindings-only PR worth it (F2, F6)", "R1_cols"), ("R2 read >= 0.50 of wall: only a columnar frame (F1) removes most of it", "R2_read"),
                 ("R3 kind1 build <= 0.75 x split build, tables equal: kind inference is a main share of the build (F2a)", "R3_kind"), ("R4 Python GC matters (F3)", "R4_pygc"),
                 ("R5 Java GC matters (F7: read A/B of -Xms)", "R5_jgc")]
        for text, key in flags:
            v = d[key]
            sd = ""
            if small is not None and small.get(key) is not None and v is not None and small[key] != v:
                sd = "  SIZE-DEPENDENT"
            out.append(f"   {key}: {'YES' if v else 'no' if v is not None else 'not measured'}  {text}{sd}")
            codes[(p, key)] = v
        if d["R2b_part"]:
            out.append(f"   R2b: the read is dominated by {d['R2b_part']} ({max(d['parts'].values()):.2f} of the read)")
        else:
            out.append("   R2b: no single part of the read reaches half (" + ", ".join(f"{k} {v:.2f}" for k, v in d["parts"].items()) + ")")
        codes[(p, "dominant")] = "READ" if d["S_read"] >= TH_READ else "BUILD" if d["S_cols"] >= TH_READ else "NONE"
    for wdt, (dflt, one, n) in sorted(fs.items()):
        ok = dflt is not None and one is not None and one <= TH_FIRST * dflt
        out.append(f"R6 first() {wdt}: first batch 1 is {one / dflt:.2f} x the default (median of {n} reps): {'YES, the eager 256-row first batch explains the constant (F4)' if ok else 'no'}")
        codes[("first", wdt)] = ok
    return out, codes


def fmt_tables(S, fs, cprof, rows_list):
    o = []
    for rows in rows_list:
        o.append(f"\nE1 / E3 seconds per phase at {rows} rows (split cells, median over reps of the steady call; W = query + drain + build + free; read = query + drain)")
        o.append(f"{'path':13s} {'n':>2s} {'read':>8s} {'build':>8s} {'free':>8s} {'W':>8s} {'spread':>6s} {'W call0':>8s} | {'call_bin':>8s} {'loads':>8s} {'glue':>8s}  (of read)")
        for p in ("to_arrow", "to_columns", "to_dataframe", "to_polars"):
            s = S.get(("split", p, rows))
            if s:
                glue = max(s["read"] - s["call_s"] - s["loads_s"], 0.0)
                o.append(f"{p:13s} {s['n']:2d} {s['read']:8.3f} {s['build']:8.3f} {s['free']:8.3f} {s['W']:8.3f} {s['W_spread']:6.2f} {s['W0']:8.3f} | {s['call_s']:8.3f} {s['loads_s']:8.3f} {glue:8.3f}")
        o.append(f"E4 Python cyclic GC at {rows} rows: split collections and seconds, W split vs W with gc.disable()")
        o.append(f"{'path':13s} {'colls':>6s} {'gc s':>8s} {'gc/W':>6s} {'W split':>8s} {'W nogc':>8s} {'drop':>6s}")
        for p in ("to_arrow", "to_columns", "to_dataframe", "to_polars"):
            s, g = S.get(("split", p, rows)), S.get(("nogc", p, rows))
            if s:
                o.append(f"{p:13s} {s['pygc_n']:6.0f} {s['pygc_s']:8.3f} {s['pygc_s'] / s['W']:6.2f} {s['W']:8.3f} " + (f"{g['W']:8.3f} {(s['W'] - g['W']) / s['W']:6.2f}" if g else f"{'-':>8s} {'-':>6s}"))
        o.append(f"E5 Java GC at {rows} rows (jgc = PrintGC, jxms = PrintGC and -Xms256m): young GCs, full GCs, pause seconds in read + build, share of read + build, eden proxy MB, W")
        o.append(f"{'path':13s} {'arm':>5s} {'young':>5s} {'full':>4s} {'pause s':>8s} {'share':>6s} {'eden MB':>8s} {'W':>8s}")
        for p in ("to_arrow", "to_columns", "to_dataframe", "to_polars"):
            for m in ("jgc", "jxms"):
                s = S.get((m, p, rows))
                if s and s["java"]:
                    j = s["java"]
                    o.append(f"{p:13s} {m:>5s} {j['young']:5.0f} {j['full']:4.0f} {j['pause_read_build_s']:8.3f} {j['pause_read_build_s'] / (s['read'] + s['build']):6.2f} {j['eden_max']:8.1f} {s['W']:8.3f}")
        o.append(f"E2 kind1 at {rows} rows: build seconds, split vs kind1, equal tables")
        for p in ("to_arrow", "to_columns", "to_polars"):
            s, k = S.get(("split", p, rows)), S.get(("kind1", p, rows))
            if s and k:
                o.append(f"{p:13s} split {s['build']:8.3f}  kind1 {k['build']:8.3f}  ratio {k['build'] / s['build']:5.2f}  equal {k['equal']}")
        o.append(f"RSS at {rows} rows (split cells, MiB): before the call, peak (VmHWM after clear_refs)")
        for p in ("to_arrow", "to_columns", "to_dataframe", "to_polars"):
            s = S.get(("split", p, rows))
            if s:
                o.append(f"{p:13s} before {s['rss0']:8.1f}  peak {s['hwm']:8.1f}")
    if fs:
        o.append("\nE6 first() median ms over the reps (default first batch 256 vs 1), the width in the first column")
        for wdt, (dflt, one, n) in sorted(fs.items()):
            o.append(f"{wdt:7s} default {dflt:8.3f} ms  first batch 1: {one:8.3f} ms  ratio {one / dflt:5.2f}  reps {n}")
    for k, r in sorted(cprof.items()):
        o.append(f"\ncProfile {k[0]} at {k[1]} rows (one call, perturbs wall: frames only), top by tottime, total {r['cprof_total_tt']:.3f} s")
        for t in r["cprof_top"][:8]:
            o.append(f"   {t['tottime']:8.3f} s  {t['ncalls']:>9d} calls  {t['func']}")
    return o


def report(results, smoke):
    rows, void, failed = load(results, smoke)
    o = [f"cells ok {len(rows)}, void {len(void)}, failed {len(failed)}"]
    for label, why in void:
        o.append(f"   VOID {label}: {why}")
    for label, why in failed:
        o.append(f"   FAILED {label}: {why}")
    bad = checksum_problems(rows)
    for b in bad:
        o.append(f"   CHECKSUM MISMATCH {b}: the verdict is invalid")
    S, fs, cprof = summarise(rows)
    rows_list = sorted({k[2] for k in S})
    o += fmt_tables(S, fs, cprof, rows_list)
    if smoke and 1000000 not in rows_list:
        o.append("\nsmoke: wiring only, no verdict")
        return o, bool(rows) and not failed and not bad
    v, _ = verdict(S, fs, rows_list)
    o.append("")
    o += v
    return o, not bad and not failed


def synth(mode, path, rows, rep, tq, td, tb, tf=0.01, call_s=0.0, loads_s=0.0, pygc_s=0.0, pygc_n=0, java_ms=None, equal=None, cpus=4):
    def call(i):
        return {"call": i, "t_query": tq, "t_drain": td, "t_build": tb, "t_free": tf, "t_wall": tq + td + tb + tf,
                "e3_query": {"call_s": 0.0, "loads_s": 0.0}, "e3_drain": {"call_s": call_s, "loads_s": loads_s},
                "gc_py": {"n": pygc_n, "s": pygc_s}, "rss_mib": {"hwm": 700.0, "before": 100.0}, "chk": [rows, rows * (rows - 1) // 2], "rows_got": rows}
    r = {"mode": mode, "path": path, "rows": rows, "rep": rep, "width": "narrow", "cpus": cpus, "ok": True, "calls": [call(0), call(1)], "java": {}, "kind1_equal": equal, "label": f"{mode}-{path}-{rows}-r{rep}"}
    if java_ms is not None:
        r["java"] = {1: {"read": {"young": 5, "full": 0, "ms": java_ms * 0.8, "eden_max": 256.0}, "build": {"young": 1, "full": 0, "ms": java_ms * 0.2, "eden_max": 256.0}}}
    return r


def synth_set(kind):
    rows = []
    for rep in (1, 2, 3):
        j = 0.01 * rep
        for n in (100000, 1000000):
            k = 10 if n == 1000000 else 1
            if kind == "read":
                rows.append(synth("split", "to_arrow", n, rep, 0.005 * k, (0.175 + j) * k, 0.04 * k, 0.01 * k, call_s=0.06 * k, loads_s=0.115 * k, pygc_s=0.005 * k, pygc_n=3))
                rows.append(synth("nogc", "to_arrow", n, rep, 0.005 * k, (0.173 + j) * k, 0.04 * k, 0.01 * k))
                rows.append(synth("jgc", "to_arrow", n, rep, 0.005 * k, (0.175 + j) * k, 0.04 * k, 0.01 * k, java_ms=4 * k))
                rows.append(synth("jxms", "to_arrow", n, rep, 0.005 * k, (0.174 + j) * k, 0.04 * k, 0.01 * k, java_ms=3 * k))
                rows.append(synth("kind1", "to_arrow", n, rep, 0.005 * k, (0.175 + j) * k, 0.039 * k, 0.01 * k, equal=True))
            else:
                rows.append(synth("split", "to_arrow", n, rep, 0.005 * k, (0.06 + j) * k, 0.16 * k, 0.015 * k, call_s=0.02 * k, loads_s=0.03 * k, pygc_s=0.04 * k, pygc_n=30))
                rows.append(synth("nogc", "to_arrow", n, rep, 0.005 * k, (0.06 + j) * k, 0.12 * k, 0.015 * k))
                rows.append(synth("jgc", "to_arrow", n, rep, 0.005 * k, (0.06 + j) * k, 0.16 * k, 0.015 * k, java_ms=50 * k))
                rows.append(synth("jxms", "to_arrow", n, rep, 0.005 * k, (0.06 + j) * k, 0.15 * k, 0.015 * k, java_ms=10 * k))
                rows.append(synth("kind1", "to_arrow", n, rep, 0.005 * k, (0.06 + j) * k, 0.10 * k, 0.015 * k, equal=True))
    for w, one in (("narrow", 1.0 if kind == "read" else 0.4), ("wide", 1.0 if kind == "read" else 0.3)):
        for rep in (1, 2, 3):
            rows.append({"mode": "first", "path": "", "rows": 0, "rep": rep, "width": w, "cpus": 4, "ok": True, "label": f"first-{w}-r{rep}", "java": {},
                         "first_blocks": [{"first_batch": 256, "median_ms": 1.0}, {"first_batch": 1, "median_ms": one}]})
    return rows


def selftest():
    text = "\n".join(["PHASE call=1 drain begin", "[1.2s] GC(3) Pause Incremental GC (CollectOnAllocation) 2048.51M->29.63M 12.895ms", "[1.2s] GC(3)   Eden: 2048.0M->0.0M", "PHASE call=1 drain end",
                      "[2.0s] GC(4) Pause Incremental GC (x) 100.00M->10.00M 5.000ms", "PHASE call=1 build begin", "[2.5s] GC(5) Pause Full GC (y) 500.00M->20.00M 100.000ms", "PHASE call=1 build end",
                      "PHASE call=None drain begin", "[0.1s] GC(0) Pause Incremental GC (z) 1.00M->1.00M 1.000ms", "PHASE call=None drain end"])
    g = parse_gc(text)
    assert set(g) == {1}, g
    assert g[1]["read"]["young"] == 1 and abs(g[1]["read"]["ms"] - 12.895) < 1e-9 and g[1]["read"]["eden_max"] == 2048.0, g
    assert g[1]["build"]["full"] == 1 and g[1]["build"]["ms"] == 100.0, g
    rows = synth_set("read")
    S, fs, _ = summarise(rows)
    v, c = verdict(S, fs, [100000, 1000000])
    assert c[("to_arrow", "dominant")] == "READ", v
    assert c[("to_arrow", "R1_cols")] is False and c[("to_arrow", "R2_read")] is True, v
    assert c[("to_arrow", "R3_kind")] is False and c[("to_arrow", "R4_pygc")] is False and c[("to_arrow", "R5_jgc")] is False, v
    assert c[("first", "narrow")] is False, v
    assert any("json.loads" in x for x in v if "R2b" in x), v
    rows = synth_set("build")
    S, fs, _ = summarise(rows)
    v, c = verdict(S, fs, [100000, 1000000])
    assert c[("to_arrow", "dominant")] == "BUILD", v
    assert c[("to_arrow", "R1_cols")] is True and c[("to_arrow", "R2_read")] is False, v
    assert c[("to_arrow", "R3_kind")] is True and c[("to_arrow", "R4_pygc")] is True and c[("to_arrow", "R5_jgc")] is True, v
    assert c[("first", "narrow")] is True and c[("first", "wide")] is True, v
    # file round trip: a void cell (cpus 8) and a failed cell are listed and excluded
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "cells"))
        for r in synth_set("read") + [synth("split", "to_arrow", 1000000, 9, 1.0, 1.0, 1.0, cpus=8)]:
            with open(os.path.join(d, "cells", r["label"] + ".json"), "w") as f:
                json.dump(r, f)
            with open(os.path.join(d, "cells", r["label"] + ".wrap.txt"), "w") as f:
                f.write("rc=0\n")
        with open(os.path.join(d, "cells", "split-to_arrow-1000000-r10.wrap.txt"), "w") as f:
            f.write("rc=1\n")
        with open(os.path.join(d, "cells", "jgc-to_arrow-1000000-r1.stdout"), "w") as f:
            f.write("PHASE call=1 drain begin\n[1.2s] GC(3) Pause Incremental GC (a) 100.00M->1.00M 40.000ms\nPHASE call=1 drain end\n")
        rep, ok = report(d, False)
        txt = "\n".join(rep)
        assert "VOID split-to_arrow-1000000-r9: cpus=8" in txt and "FAILED split-to_arrow-1000000-r10" in txt, txt
        assert not ok
        rows, void, failed = load(d, False)
        assert len(void) == 1 and len(failed) == 1 and len(rows) == len(synth_set("read")), (len(void), len(failed), len(rows))
    print("score.py selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not a.results:
        ap.error("--results DIR or --selftest")
    o, ok = report(a.results, a.smoke)
    print("\n".join(o))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

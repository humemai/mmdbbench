#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/native-wheel-large-result-analysis-20261109.md.
profile.py: ONE fresh process = ONE cell of the bindings read-path profile. UNTIMED PROFILE: the seconds it prints are phase shares for a decision rule, not a speed claim.
usage: python -I profile.py --tree DIR --db DB --mode MODE --path PATH --rows N --rep R --width W --out FILE.json [--calls 2] [--first-calls 50]
  --tree  the unzipped NATIVE wheel tree (put first on sys.path here, so `python -I` can be used; PYTHONPATH is ignored by -I)
  --db    a fresh copy of the template database (type D, 1,000,000 documents)
Modes (README.md says what each one decides):
  split   default settings; the read split into phases: query (statement + first 256-row batch), drain (rs._drain_dicts()), build (the column step of the public method), free (drop of the row dicts).
          Also: Python cyclic-GC callbacks (count, seconds, per phase) and counters around lib.call_bin / lib.call (Java encode + copies + ctypes) and codec.loads_tagged (json.loads), E1, E3 and the E4 reference.
  nogc    as split with gc.disable() around each measured call (E4)
  jgc     as split; the launcher sets ARCADEDB_NATIVE_ISOLATE_ARGS with -XX:+PrintGC -XX:+VerboseGC; PHASE marker lines go to the same stdout so score.py can put each Java collection in a phase (E5)
  jxms    as jgc plus -Xms256m (E5)
  kind1   as split with columns._kind replaced by a lookup on the first non-null value; the result is compared with the unpatched one (E2)
  cprof   ONE call of the public method under cProfile (100k rows is enough); top frames by tottime (C2 evidence); never mixed with a counter cell
  first   E6: rs.first() with database._FIRST_BATCH 256 (default) against 1, alternating blocks (ABBA), on --width narrow or wide
Every measured cell does one untimed warm-up call at 10,000 rows, then --calls measured calls (call 0 = first, the last = steady; score.py headlines the last)."""
import argparse
import cProfile
import gc
import io
import json
import os
import pstats
import statistics
import sys
import time
from datetime import date, datetime
from decimal import Decimal

sys.dont_write_bytecode = True   # the wheel tree is a pinned input of another study: never write .pyc into it
MODES = ("split", "nogc", "jgc", "jxms", "kind1", "cprof", "first")
PATHS = ("to_arrow", "to_columns", "to_dataframe", "to_polars")
PC = time.perf_counter


def columns_for(width):
    if width == "wide":
        return ["id"] + [f"i{k}" for k in range(16)] + [f"d{k}" for k in range(16)] + [f"s{k}" for k in range(17)]
    return ["id", "grp", "val", "cat"]


def vm(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0
    return None


def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--mode", required=True, choices=MODES)
    ap.add_argument("--path", default="")
    ap.add_argument("--rows", type=int, default=100000)
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--width", default="narrow", choices=("narrow", "wide"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--calls", type=int, default=2)
    ap.add_argument("--first-calls", type=int, default=50)
    args = ap.parse_args()
    if args.mode != "first" and args.path not in PATHS:
        sys.exit(f"profile.py: --path must be one of {PATHS}")
    if args.mode == "kind1" and args.path == "to_dataframe":
        sys.exit("profile.py: kind1 does not apply to to_dataframe (pandas does not call columns._kind)")
    sys.path.insert(0, os.path.abspath(args.tree))

    import numpy as np
    import pandas as pd
    import polars as pl
    import pyarrow as pa
    import pyarrow.compute as pac

    import arcadedb as a
    from arcadedb._native import columns as K
    from arcadedb._native import database as D
    from arcadedb._native import lib as L

    tree = os.path.abspath(args.tree)
    here_ok = os.path.abspath(a.__file__).startswith(tree + os.sep)
    cols = columns_for(args.width)
    colsql = ", ".join(cols)
    state = {"phase": None, "call": None}
    gcrec = []
    gct = {}

    def gc_cb(ph, info):
        if ph == "start":
            gct["s"] = PC()
        else:
            gcrec.append((state["call"], state["phase"], info["generation"], PC() - gct["s"], info["collected"]))

    gc.callbacks.append(gc_cb)

    acc = {"call_s": 0.0, "call_n": 0, "loads_s": 0.0, "loads_n": 0}
    counters = args.mode in ("split", "nogc", "jgc", "jxms", "kind1")
    if counters:
        orig_call_bin, orig_call, orig_loads = L.call_bin, L.call, D.loads_tagged

        def w_call_bin(*x, **k):
            t = PC()
            r = orig_call_bin(*x, **k)
            acc["call_s"] += PC() - t
            acc["call_n"] += 1
            return r

        def w_call(*x, **k):
            t = PC()
            r = orig_call(*x, **k)
            acc["call_s"] += PC() - t
            acc["call_n"] += 1
            return r

        def w_loads(*x, **k):
            t = PC()
            r = orig_loads(*x, **k)
            acc["loads_s"] += PC() - t
            acc["loads_n"] += 1
            return r

        L.call_bin, L.call, D.loads_tagged = w_call_bin, w_call, w_loads

    orig_kind = K._kind
    tmap = {bool: "b", int: "i", float: "f", datetime: "dt", date: "dt", Decimal: "dec"}

    def fast_kind(values):
        for v in values:
            if v is not None:
                return tmap.get(type(v), "obj")
        return "obj"

    if args.mode == "kind1":
        K._kind = fast_kind

    def mark(name, which):
        print(f"PHASE call={state['call']} {name} {which}", flush=True)

    def phase(name, fn):
        state["phase"] = name
        mark(name, "begin")
        t = PC()
        r = fn()
        dt = PC() - t
        mark(name, "end")
        state["phase"] = None
        return r, dt

    def diff(b, e):
        return {k: e[k] - b[k] for k in e}

    def checksum(path, out):
        if path == "to_arrow":
            return out.num_rows, int(pac.sum(out["id"]).as_py())
        if path == "to_columns":
            return len(out["id"]), int(np.sum(out["id"]))
        if path == "to_dataframe":
            return len(out), int(out["id"].sum())
        return out.height, int(out["id"].sum())

    def same(path, x, y):
        if path in ("to_arrow", "to_polars"):
            return bool(x.equals(y))
        if list(x) != list(y):
            return False
        for k in x:
            if hasattr(x[k], "dtype"):
                if not np.array_equal(x[k], y[k]):
                    return False
            elif x[k] != y[k]:
                return False
        return True

    def build_ref(path, rows):
        if path == "to_arrow":
            return K.to_arrow(rows, None)
        if path == "to_columns":
            return K.to_columns(rows, None)
        return pl.from_arrow(K.to_arrow(rows, None))

    db = a.open_database(args.db)
    info = {
        "mode": args.mode, "path": args.path, "rows": args.rows, "rep": args.rep, "width": args.width,
        "backend": a.__backend__, "version": a.__version__, "tree_ok": here_ok, "python": sys.version.split()[0],
        "cpus": len(os.sched_getaffinity(0)), "numpy": np.__version__, "pyarrow": pa.__version__, "pandas": pd.__version__, "polars": pl.__version__,
        "isolate_args": os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""), "next_bin": bool(getattr(L, "NEXT_BIN", False)),
        "binary_reply": bool(getattr(D, "_BINARY_REPLY", False)), "first_batch": D._FIRST_BATCH, "next_batch": D._NEXT_BATCH,
        "gc_thresholds": list(gc.get_threshold()), "gc_enabled_at_start": gc.isenabled(), "calls": [], "ok": True, "problems": [],
    }
    if a.__backend__ != "native":
        info["ok"] = False
        info["problems"].append(f"backend is {a.__backend__}, not native")
    if not here_ok:
        info["ok"] = False
        info["problems"].append(f"arcadedb imported from {a.__file__}, not from {tree}")

    def finish():
        info["gc_callbacks_total"] = len(gcrec)
        info["rss_end_mib"] = vm("VmRSS")
        tmp = args.out + ".tmp"
        with open(tmp, "w") as f:
            json.dump(info, f, indent=1)
        os.replace(tmp, args.out)
        sys.stdout.flush()
        db.close()
        os._exit(0 if info["ok"] else 3)

    if args.mode == "first":
        orig_fb = D._FIRST_BATCH
        q = f"SELECT {colsql} FROM D LIMIT 1000000"
        for _ in range(20):
            rs = db.query("sql", q)
            rs.first()
            rs = None
        blocks, bad = [], 0
        for fb in (256, 1, 1, 256, 256, 1, 1, 256):
            D._FIRST_BATCH = fb
            ts = []
            for _ in range(args.first_calls):
                t = PC()
                rs = db.query("sql", q)
                r = rs.first()
                dt = PC() - t
                if r is None or r.get("id") is None:
                    bad += 1
                ts.append(dt)
                rs = r = None
            blocks.append({"first_batch": fb, "median_ms": statistics.median(ts) * 1000.0, "mean_ms": statistics.fmean(ts) * 1000.0})
        D._FIRST_BATCH = orig_fb
        info["first_blocks"] = blocks
        info["first_bad"] = bad
        if bad:
            info["ok"] = False
            info["problems"].append(f"{bad} first() calls returned no row")
        finish()

    n = args.rows

    def query_sql(rows):
        return f"SELECT {colsql} FROM D LIMIT {rows}"

    def public_call(path, rs):
        return getattr(rs, path)()

    # one untimed warm-up call at 10,000 rows (same settings; its GC lines come before the first marker of call 0)
    rs = db.query("sql", query_sql(10000))
    warm = public_call(args.path, rs)
    del rs, warm
    gc.collect()

    if args.mode == "cprof":
        rs = db.query("sql", query_sql(n))
        pr = cProfile.Profile()
        pr.enable()
        out = public_call(args.path, rs)
        pr.disable()
        got = checksum(args.path, out)
        st = pstats.Stats(pr)
        buf = io.StringIO()
        pstats.Stats(pr, stream=buf).sort_stats("tottime").print_stats(30)
        with open(args.out + ".txt", "w") as f:
            f.write(buf.getvalue())
        top = sorted(st.stats.items(), key=lambda kv: kv[1][2], reverse=True)[:15]
        info["cprof_total_tt"] = st.total_tt
        info["cprof_top"] = [{"func": f"{k[0]}:{k[1]}:{k[2]}", "ncalls": v[1], "tottime": v[2], "cumtime": v[3]} for k, v in top]
        info["rows_got"], info["chk"] = got
        if got[0] != n:
            info["ok"] = False
            info["problems"].append(f"got {got[0]} rows, wanted {n}")
        finish()

    for call in range(args.calls):
        gc.collect()
        if args.mode == "nogc":
            gc.disable()
        state["call"] = call
        rec = {"call": call}
        r0 = vm("VmRSS")
        rec["hwm_reset"] = reset_hwm()
        s0 = dict(acc)
        t_all = PC()
        rs, rec["t_query"] = phase("query", lambda: db.query("sql", query_sql(n)))
        s1 = dict(acc)
        r1 = vm("VmRSS")
        rows, rec["t_drain"] = phase("drain", rs._drain_dicts)
        s2 = dict(acc)
        r2 = vm("VmRSS")
        box = {"rows": rows}
        del rows
        if args.path == "to_arrow":
            out, rec["t_build"] = phase("build", lambda: K.to_arrow(box["rows"], None))
            rec["t_build_a"] = rec["t_build_b"] = None
        elif args.path == "to_columns":
            out, rec["t_build"] = phase("build", lambda: K.to_columns(box["rows"], None))
            rec["t_build_a"] = rec["t_build_b"] = None
        elif args.path == "to_dataframe":
            out, rec["t_build"] = phase("build", lambda: pd.DataFrame(box["rows"]))
            rec["t_build_a"] = rec["t_build_b"] = None
        else:
            tbl, rec["t_build_a"] = phase("build_a", lambda: K.to_arrow(box["rows"], None))
            out, rec["t_build_b"] = phase("build_b", lambda: pl.from_arrow(tbl))
            rec["t_build"] = rec["t_build_a"] + rec["t_build_b"]
            del tbl
        r3 = vm("VmRSS")
        _, rec["t_free"] = phase("free", box.clear)
        r4 = vm("VmRSS")
        rec["t_wall"] = rec["t_query"] + rec["t_drain"] + rec["t_build"] + rec["t_free"]
        rec["t_end_to_end"] = PC() - t_all
        if args.mode == "nogc":
            gc.enable()
        rec["e3_query"] = diff(s0, s1)
        rec["e3_drain"] = diff(s1, s2)
        rec["rss_mib"] = {"before": r0, "after_query": r1, "after_drain": r2, "after_build": r3, "after_free": r4, "hwm": vm("VmHWM")}
        mine = [g for g in gcrec if g[0] == call]
        by_phase, by_gen = {}, {}
        for _c, ph, gen, dt, _col in mine:
            e = by_phase.setdefault(ph or "none", [0, 0.0])
            e[0] += 1
            e[1] += dt
            by_gen[str(gen)] = by_gen.get(str(gen), 0) + 1
        rec["gc_py"] = {"n": len(mine), "s": sum(g[3] for g in mine), "by_gen": by_gen, "by_phase": by_phase}
        got = checksum(args.path, out)
        rec["rows_got"], rec["chk"] = got
        if got[0] != n:
            info["ok"] = False
            info["problems"].append(f"call {call}: got {got[0]} rows, wanted {n}")
        # a generation-0 collection that fires right after gc.enable() (phase "none", outside every measured window) is not a collection inside the call
        n_in = sum(v[0] for k, v in rec["gc_py"]["by_phase"].items() if k != "none")
        if args.mode == "nogc" and n_in != 0:
            info["ok"] = False
            info["problems"].append(f"call {call}: {n_in} Python collections inside the measured windows with gc disabled")
        info["calls"].append(rec)
        if args.mode == "kind1" and call == args.calls - 1:
            K._kind = orig_kind
            rs2 = db.query("sql", query_sql(n))
            rows2 = rs2._drain_dicts()
            ref = build_ref(args.path, rows2)
            info["kind1_equal"] = same(args.path, out, ref)
            if not info["kind1_equal"]:
                info["ok"] = False
                info["problems"].append("kind1 result differs from the unpatched result")
            del rows2, ref
        out = None
        gc.collect()
    finish()


main()

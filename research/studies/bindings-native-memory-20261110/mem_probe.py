#!/usr/bin/env python3
"""REMOVE WHEN: the native-memory fix of #333 and #335 is merged and its numbers are in the PR threads (README.md in this folder).
mem_probe.py: ONE fresh process, ONE shape, ONE wheel tree (put first on sys.path): a warm call, then MP_CALLS measured calls, and per call
the wall time, the peak RSS (VmHWM after a clear_refs reset), RssAnon before and after, the cgroup anon growth, what the Python side did
inside the call (every columnar.pack and bulk._send: wall, rows, RssAnon before and after), and, in ONE extra traced call after the measured
ones, a tracemalloc view (numpy allocations are tracked) of every pack plus a 2 ms RssAnon sampler (the peak inside the call and when).

Shapes (the data are the pure functions of the post1 glue A/B study, shapes_data.py = copies of its generators; the DDL is copied too):
  li_date  LineItem, 10 columns, l_shipdate DATE, one pyarrow table of 122,880 rows per call through insert_arrow(batch_size=rows)
  e2_ar    Product vertex type, pid/views INTEGER and embedding ARRAY_OF_FLOATS (64), 50,000 rows per call through insert_arrow (batch 10,000)
  g1_df    Person vertex type with a unique index, 5,000 rows per call through insert_dataframe, MP_CALLS_G1 calls (default 20)
  l3d_ar   Article vertex type, vid and embedding (96), 10,000 rows per call through insert_arrow
Environment: MP_TREE (the unzipped wheel or an overlay of it), MP_DB (fresh folder), MP_SHAPE, MP_CALLS (default 3), MP_ARM (label), MP_SMOKE=1
(small rows), MP_TRACE=0 to skip the traced call, MP_BATCH (the batch_size of insert_arrow for li_date and e2_ar; default rows and 10,000). Output: one JSON object per line on stdout (kind = info | call | traced | end).
Never run it by hand on cores that are not yours: run.sh starts it through tools/quiet_build.sh."""
import gc
import json
import os
import sys
import threading
import time

sys.dont_write_bytecode = True   # the wheel trees are pinned inputs
PC = time.perf_counter
HERE = os.path.dirname(os.path.abspath(__file__))


def emit(**kw):
    print(json.dumps(kw, sort_keys=True), flush=True)


def anon_mib():
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("RssAnon:"):
                    return int(line.split()[1]) / 1024.0
    except OSError:
        pass
    return -1.0


def smaps_anon(top=10):
    """RssAnon split by mapping: {total_mib, by_kind: {heap, stack, anon_mmap, file_private}, top: the biggest anonymous mappings (start, size_mib, anon_mib, path)}."""
    maps, cur = [], None
    try:
        with open("/proc/self/smaps") as f:
            for line in f:
                head = line.split()
                if "-" in head[0] and ":" not in head[0]:
                    lo, hi = (int(x, 16) for x in head[0].split("-"))
                    cur = {"start": hex(lo), "size_mib": (hi - lo) / 1048576.0, "perm": head[1], "path": head[5] if len(head) > 5 else "", "anon_mib": 0.0}
                    maps.append(cur)
                elif cur is not None and line.startswith("Anonymous:"):
                    cur["anon_mib"] = int(head[1]) / 1024.0
    except OSError:
        return {}
    kinds = {"heap": 0.0, "stack": 0.0, "anon_mmap": 0.0, "file_private": 0.0}
    for m in maps:
        k = "heap" if m["path"] == "[heap]" else "stack" if m["path"].startswith("[stack") else "anon_mmap" if not m["path"] else "file_private"
        kinds[k] += m["anon_mib"]
    big = sorted((m for m in maps if m["anon_mib"] > 0), key=lambda m: -m["anon_mib"])[:top]
    return {"total_mib": sum(kinds.values()), "by_kind": kinds, "top": big}


class Sampler(threading.Thread):
    """RssAnon every 2 ms: the peak and the time it was reached, relative to start()."""

    def __init__(self):
        super().__init__(daemon=True)
        self.stop_flag = False
        self.peak = 0.0
        self.peak_t = 0.0
        self.t0 = PC()
        self.series = []

    def run(self):
        while not self.stop_flag:
            a = anon_mib()
            t = PC() - self.t0
            if a > self.peak:
                self.peak, self.peak_t = a, t
            self.series.append((round(t, 3), round(a, 1)))
            time.sleep(0.002)


def main():
    sys.path.append(HERE)   # python -I keeps the script folder off sys.path; the wheel tree goes FIRST below
    import shapes_data as glue
    tree = os.path.abspath(os.environ["MP_TREE"])
    dbpath = os.environ["MP_DB"]
    shape = os.environ["MP_SHAPE"]
    smoke = os.environ.get("MP_SMOKE") == "1"
    ncalls = int(os.environ.get("MP_CALLS", "3"))
    sys.path.insert(0, tree)
    import numpy as np
    import pyarrow as pa

    import arcadedb as a

    here_ok = os.path.abspath(a.__file__).startswith(tree + os.sep)
    cpus = sorted(os.sched_getaffinity(0))
    emit(kind="info", arm=os.environ.get("MP_ARM", "?"), shape=shape, backend=a.__backend__, version=a.__version__, tree=tree, tree_ok=here_ok,
         cpus=cpus, numpy=np.__version__, pyarrow=pa.__version__, pool=pa.default_memory_pool().backend_name, smoke=smoke,
         isolate=os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""))
    if a.__backend__ != "native" or not here_ok:
        emit(kind="end", ok=False, why=f"backend {a.__backend__}, imported from {a.__file__}")
        os._exit(3)

    # ---- spies on the Python side of the columnar entry (present in both wheels; the tree decides what they see)
    events = []
    traced = {"on": False}
    try:
        import tracemalloc

        from arcadedb._native import bulk, columnar
        orig_pack, orig_send = columnar.pack, bulk._send

        def spy_pack(columns, declared):
            a0, t0 = anon_mib(), PC()
            if traced["on"]:
                tracemalloc.reset_peak()
                c0 = tracemalloc.get_traced_memory()[0]
            out = orig_pack(columns, declared)
            ev = {"ev": "pack", "wall_s": PC() - t0, "rows": None if out is None else out[0], "cols": len(columns), "anon_before": a0,
                  "anon_after": anon_mib()}
            if out is not None:
                ev["packed_mib"] = sum(c.data[1] + c.aux[1] + c.nulls[1] for c in out[1]) / 1048576.0
            if traced["on"]:
                cur, peak = tracemalloc.get_traced_memory()
                ev["tm_start_mib"], ev["tm_end_mib"], ev["tm_peak_mib"] = c0 / 1048576.0, cur / 1048576.0, peak / 1048576.0
            events.append(ev)
            return out

        def spy_send(db, type_name, packed, rows, commit_every, prefix, fid=None):
            a0, t0 = anon_mib(), PC()
            r = orig_send(db, type_name, packed, rows, commit_every, prefix, fid)
            events.append({"ev": "send", "wall_s": PC() - t0, "rows": rows, "commit": commit_every, "anon_before": a0, "anon_after": anon_mib()})
            return r

        columnar.pack, bulk._send = spy_pack, spy_send
    except ImportError as e:   # a tree without the columnar entry: no spies
        emit(kind="info", spies=f"none ({e})")
    db = a.create_database(dbpath)
    read_cg, cg_base = glue.cgroup_reader()

    def ddl(*stmts):
        for s in stmts:
            db.command("sql", s)

    DIM = {"e2_ar": 64, "l3d_ar": 96}
    if shape == "li_date":
        rows, warm_rows, calls = (5_000 if smoke else 122_880), None, ncalls
        names = glue.LI_NUM + glue.LI_STR
        sqlt = dict(glue.LI_SQL, l_shipdate="DATE")
        writers = int(db.async_executor().get_parallel_level())
        nb = writers or os.cpu_count() or 2
        for t in ("LineItem", "LineItemW"):
            ddl(f"CREATE DOCUMENT TYPE {t} BUCKETS {nb}", *[f"CREATE PROPERTY {t}.{c} {sqlt[c]}" for c in names])
        target, twin = "LineItem", "LineItemW"

        def make(start):
            allc = glue.li_columns(np, start, rows)
            cols = {c: allc[c] for c in names}
            arrs = {}
            for c in names:
                if c == "l_shipdate":
                    arrs[c] = pa.array(np.array(cols[c].tolist(), dtype="datetime64[D]"))
                else:
                    arrs[c] = pa.array(cols[c].tolist() if cols[c].dtype == object else cols[c])
            return pa.table(arrs)

        def load(t, pl):
            return db.insert_arrow(t, pl, batch_size=int(os.environ.get("MP_BATCH") or rows))
    elif shape == "e2_ar":
        rows, calls = (5_000 if smoke else 50_000), ncalls
        for t in ("Product", "ProductW"):
            ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.pid INTEGER", f"CREATE PROPERTY {t}.views INTEGER", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
        target, twin = "Product", "ProductW"

        def make(start):
            cols = glue.product_columns(np, start, rows)
            d = {k: pa.array(v) for k, v in cols.items()}
            d["embedding"] = pa.FixedSizeListArray.from_arrays(pa.array(glue.vec_matrix(np, start, rows, 64, 131).reshape(-1), type=pa.float32()), 64)
            return pa.table(d)

        def load(t, pl):
            return db.insert_arrow(t, pl, batch_size=int(os.environ.get("MP_BATCH") or 10_000))
    elif shape == "l3d_ar":
        rows, calls = (2_500 if smoke else 10_000), int(os.environ.get("MP_CALLS_L3D", "10"))
        for t in ("Article", "ArticleW"):
            ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.vid INTEGER", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
        target, twin = "Article", "ArticleW"

        def make(start):
            d = {k: pa.array(v) for k, v in glue.article_columns(np, start, rows).items()}
            d["embedding"] = pa.FixedSizeListArray.from_arrays(pa.array(glue.vec_matrix(np, start, rows, 96, 257).reshape(-1), type=pa.float32()), 96)
            return pa.table(d)

        def load(t, pl):
            return db.insert_arrow(t, pl)
    elif shape == "g1_df":
        import pandas as pd
        rows, calls = (1_000 if smoke else 5_000), int(os.environ.get("MP_CALLS_G1", "20"))
        for t in ("Person", "PersonW"):
            ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.id LONG", f"CREATE PROPERTY {t}.name STRING", f"CREATE PROPERTY {t}.age INTEGER",
                f"CREATE PROPERTY {t}.city STRING", f"CREATE INDEX ON {t} (id) UNIQUE")
        target, twin = "Person", "PersonW"

        def make(start):
            cols = glue.person_columns(np, start, rows)
            return pd.DataFrame({k: (v if hasattr(v, "dtype") else list(v)) for k, v in cols.items()})

        def load(t, pl):
            return db.insert_dataframe(t, pl)
    else:
        emit(kind="end", ok=False, why=f"unknown shape {shape}")
        os._exit(2)

    # ---- warm call into the twin type (untimed, unmeasured), as the glue study
    warm_n = {"li_date": 1, "e2_ar": 1, "l3d_ar": 2, "g1_df": 4}[shape]
    for k in range(warm_n):
        pl = make(10 ** 9 + k * rows)
        if load(twin, pl) != rows:
            emit(kind="end", ok=False, why="warm-up returned another row count")
            os._exit(4)
        del pl
    gc.collect()
    events.clear()
    pool = pa.default_memory_pool()
    gc.collect()
    glue.reset_hwm()
    w0 = glue.proc_mem()
    cg0 = read_cg() if read_cg else None
    emit(kind="smaps", at="window_start", **smaps_anon())
    emit(kind="info", window_start=w0, arrow_alloc_mib=pa.total_allocated_bytes() / 1048576.0, arrow_max_mib=pool.max_memory() / 1048576.0, cgroup=cg_base)
    total, hwm_all, cols_keep = 0.0, 0.0, None
    for k in range(calls):
        glue.reset_hwm()
        m0 = glue.proc_mem()
        pl = make(k * rows)          # the study builds the payload inside the window and keeps the previous one until this assignment
        cols_keep = pl
        m1 = glue.proc_mem()
        hwm_gen = m1.get("VmHWM", 0.0)
        glue.reset_hwm()
        events.clear()
        t0 = PC()
        n = load(target, pl)
        wall = PC() - t0
        m2 = glue.proc_mem()
        if n != rows:
            emit(kind="end", ok=False, why=f"call {k} returned {n}")
            os._exit(5)
        total += wall
        hwm_all = max(hwm_all, hwm_gen, m2.get("VmHWM", 0.0))
        packs = [e for e in events if e["ev"] == "pack"]
        sends = [e for e in events if e["ev"] == "send"]
        emit(kind="call", k=k, rows=rows, wall_s=wall, anon_before_gen=m0.get("RssAnon"), anon_before_call=m1.get("RssAnon"), anon_after_call=m2.get("RssAnon"),
             hwm_gen_mib=hwm_gen, hwm_call_mib=m2.get("VmHWM"), rss_after_call=m2.get("VmRSS"),
             n_pack=len(packs), pack_wall_s=sum(e["wall_s"] for e in packs), pack_max_rows=max([e["rows"] or 0 for e in packs] or [0]),
             pack_packed_mib_max=max([e.get("packed_mib", 0.0) for e in packs] or [0.0]),
             pack_anon_growth_mib=sum(e["anon_after"] - e["anon_before"] for e in packs),
             n_send=len(sends), send_wall_s=sum(e["wall_s"] for e in sends), send_max_rows=max([e["rows"] for e in sends] or [0]),
             send_anon_growth_mib=sum(e["anon_after"] - e["anon_before"] for e in sends), arrow_alloc_mib=pa.total_allocated_bytes() / 1048576.0)
    gc.collect()
    wend = glue.proc_mem()
    cg1 = read_cg() if read_cg else None
    rec = {"kind": "window", "calls": calls, "rows": rows * calls, "wall_s": total, "hwm_mib": hwm_all, "anon_end_mib": wend.get("RssAnon"),
           "anon_end_nogc_pending": True, "anon_growth_mib": wend.get("RssAnon", 0) - w0.get("RssAnon", 0), "arrow_max_mib": pool.max_memory() / 1048576.0}
    if cg0 and cg1:
        rec["cg_anon_growth_mib"] = (cg1["anon"] - cg0["anon"]) / 1048576.0
    emit(**rec)
    emit(kind="smaps", at="window_end", **smaps_anon())
    del cols_keep
    # ---- one traced call: tracemalloc over the Python side (numpy allocations included) and a 2 ms RssAnon sampler; NOT a timing
    if os.environ.get("MP_TRACE", "1") == "1":
        import tracemalloc
        pl = make(calls * rows + 5 * 10 ** 8)
        gc.collect()
        tracemalloc.start()
        traced["on"] = True
        events.clear()
        sm = Sampler()
        sm.start()
        a0 = anon_mib()
        t0 = PC()
        n = load(target, pl)
        wall = PC() - t0
        sm.stop_flag = True
        sm.join()
        traced["on"] = False
        cur, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        emit(kind="traced", rows=rows, wall_s=wall, anon_start=a0, anon_peak_sampled=sm.peak, anon_peak_at_s=sm.peak_t, anon_end=anon_mib(),
             tm_peak_whole_call_mib=peak / 1048576.0, events=events, series=sm.series[:: max(1, len(sm.series) // 200)])
    # ---- what the database holds (the digest of the rows is the glue study's job; here only the count)
    got = int(db.query("sql", f"SELECT count(*) AS n FROM {target}").to_list()[0]["n"])
    emit(kind="end", ok=True, count=got, expected=rows * calls + (rows if os.environ.get("MP_TRACE", "1") == "1" else 0))
    try:
        db.close()
    except Exception:  # noqa: BLE001
        pass
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()

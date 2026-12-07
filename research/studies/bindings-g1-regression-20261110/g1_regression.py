#!/usr/bin/env python3
"""REMOVE WHEN: the g1 regression of the JVM wheel (README.md in this folder) is fixed and the fix is released.
g1_regression.py: ONE fresh process = ONE cell. UNTIMED PROFILE and a memory reading, not a speed claim by itself (run.sh makes the A/B/C comparison).
usage: python -I g1_regression.py --tree DIR --mode profile|micro|mem --db NEWDIR [--calls N] [--warm N] [--rows N]
Shapes are those of repros/bindings-ingest-profile-20261109/profile.py (data is a pure function of the row number):
  profile  g1: row dicts {id int, name str, age int, city str}, 5,000 rows per create_vertices call in one db.graph_batch(use_wal=True, expected_edge_count=...),
           3 warm-up calls on a twin type, then 20 UNPROFILED calls (wall per call) and 20 calls under cProfile (top 25 by cumulative and by own time).
  micro    the pieces of one g1 chunk the candidate added, timed one by one on the tree's own functions (a function the tree lacks is skipped), 200 repetitions, median.
  mem      l3d: 10,000 rows per create_vertices call {vid int, embedding = to_java_float_array(96 floats)} in one graph_batch(batch_size=10000, commit_every=10000, use_wal=True);
           VmHWM is reset (clear_refs 5) after the warm-up, then --calls (default 1) measured calls; prints peak RSS, peak and final RssAnon (a 2 ms sampler thread) above the pre-load level.
Output lines start with RESULT, TOP, MICRO or MEM so run.sh can parse them."""
import argparse
import cProfile
import gc
import io
import os
import pstats
import statistics
import sys
import threading
import time

sys.dont_write_bytecode = True  # the wheel trees are pinned inputs: never write .pyc into them
PC = time.perf_counter
DIM = 96


def status(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0  # MiB
    return None


def person_rows(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    ids, ages = r.tolist(), (18 + (r * 37) % 73).tolist()
    names = [f"person_{k}" for k in ids]
    cities = [f"city_{k}" for k in ((r * 11) % 50).tolist()]
    return [{"id": i, "name": nm, "age": ag, "city": c} for i, nm, ag, c in zip(ids, names, ages, cities)]


def vec_matrix(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    j = np.arange(DIM, dtype=np.int64)
    return (((r[:, None] * 257 + j[None, :] * 17) % 1000).astype(np.float32)) / np.float32(1000.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--mode", choices=("profile", "micro", "mem"), required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--calls", type=int, default=None)
    ap.add_argument("--warm", type=int, default=None)
    ap.add_argument("--rows", type=int, default=None)
    args = ap.parse_args()
    tree = os.path.abspath(args.tree)
    sys.path.insert(0, tree)
    import numpy as np

    import arcadedb as a
    from arcadedb import type_conversion as T

    here_ok = os.path.abspath(a.__file__).startswith(tree + os.sep)
    print(f"RESULT tree_ok={int(here_ok)} backend={a.__backend__} version={a.__version__} cpus={len(os.sched_getaffinity(0))} numpy={np.__version__}")
    if not here_ok or a.__backend__ != "jvm":
        sys.exit("g1_regression.py: wrong tree or backend")
    mode = args.mode
    if os.environ.get("G1_BULK_CHUNK"):  # experiment only: rows per boundary crossing of create_vertices (the class default is 100,000)
        from arcadedb.graph_batch import GraphBatch

        GraphBatch._BULK_CHUNK = int(os.environ["G1_BULK_CHUNK"])
        print(f"RESULT bulk_chunk={GraphBatch._BULK_CHUNK}")
    db = a.create_database(args.db)

    def ddl(*stmts):
        for s in stmts:
            db.command("sql", s)

    try:
        if mode == "profile":
            rows, calls, warm = args.rows or 5000, args.calls or 20, args.warm if args.warm is not None else 3
            for t in ("PersonW", "Person", "PersonP"):
                ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.id LONG", f"CREATE PROPERTY {t}.name STRING", f"CREATE PROPERTY {t}.age INTEGER",
                    f"CREATE PROPERTY {t}.city STRING", f"CREATE INDEX ON {t} (id) UNIQUE")

            def load(t, n_calls, base, prof=None):
                gbc = db.graph_batch(use_wal=True, expected_edge_count=10 * rows * n_calls)
                gb = gbc.__enter__()
                walls = []
                try:
                    for k in range(n_calls):
                        chunk = person_rows(np, base + k * rows, rows)
                        t0 = PC()
                        if prof:
                            prof.enable()
                        rids = gb.create_vertices(t, chunk)
                        if prof:
                            prof.disable()
                        walls.append(PC() - t0)
                        if len(rids) != rows:
                            raise RuntimeError(f"{len(rids)} rids, wanted {rows}")
                finally:
                    gbc.__exit__(None, None, None)
                return walls

            load("PersonW", warm, 10**9, None)
            gc.collect()
            walls = load("Person", calls, 0, None)
            print(f"RESULT g1_total_s={sum(walls):.6f} g1_per_call_ms={1000 * sum(walls) / len(walls):.4f} g1_median_call_ms={1000 * statistics.median(walls):.4f} calls={len(walls)} rows={rows}")
            gc.collect()
            prof = cProfile.Profile()
            pw = load("PersonP", calls, 0, prof)
            print(f"RESULT profiled_total_s={sum(pw):.6f} profiled_per_call_ms={1000 * sum(pw) / len(pw):.4f}")
            for sort in ("cumulative", "tottime"):
                buf = io.StringIO()
                pstats.Stats(prof, stream=buf).sort_stats(sort).print_stats(25)
                for line in buf.getvalue().splitlines():
                    if line.strip():
                        print(f"TOP {sort} {line}")
            n = db.query("sql", "select count(*) as c from Person").first().get("c")
            print(f"RESULT stored={n} expected={calls * rows}")
        elif mode == "micro":
            import itertools

            reps, rows = args.calls or 200, args.rows or 5000
            chunk = person_rows(np, 0, rows)
            text = T.json_bulk_dumps(chunk) if hasattr(T, "json_bulk_dumps") else None
            import json

            def med(fn):
                ts = []
                for _ in range(reps):
                    t0 = PC()
                    fn()
                    ts.append(PC() - t0)
                return 1000 * statistics.median(ts)

            def show(name, fn):
                if fn is None:
                    print(f"MICRO {name} skipped (not in this tree)")
                    return
                ms = med(fn)
                print(f"MICRO {name} median_ms={ms:.4f} per_row_us={1000 * ms / rows:.4f}")

            raw = json.dumps(chunk)
            print(f"RESULT text_bytes={len(raw)} rows={rows}")
            show("json.dumps(chunk)", lambda: json.dumps(chunk))
            show("json.dumps(chunk, allow_nan=False)", lambda: json.dumps(chunk, allow_nan=False))
            for nm in ("_SUBNORMAL_EXPONENT", "_SURROGATE_ESCAPE", "_INT64_OVERFLOW"):
                pat = getattr(T, nm, None)
                show(f"{nm}.search(text)", (lambda p=pat: p.search(raw)) if pat is not None else None)
            show("_rows_need_walk(chunk, False)", (lambda: T._rows_need_walk(chunk, False)) if hasattr(T, "_rows_need_walk") else None)
            show("_dumps_once(chunk, False)", (lambda: T._dumps_once(chunk, False)) if hasattr(T, "_dumps_once") else None)
            show("json_bulk_dumps(chunk)", (lambda: T.json_bulk_dumps(chunk)) if hasattr(T, "json_bulk_dumps") else None)
            show("screen_vertex_rows(chunk, set())", (lambda: T.screen_vertex_rows(chunk, set())) if hasattr(T, "screen_vertex_rows") else None)
            show("json_bulk_dumps(chunk, vetted=True)", (lambda: T.json_bulk_dumps(chunk, vetted=True)) if hasattr(T, "screen_vertex_rows") else None)
            show("[row or {} for row in chunk]", lambda: [row or {} for row in chunk])
            if hasattr(T, "classify_vertex_rows"):
                import inspect

                n_par = len(inspect.signature(T.classify_vertex_rows).parameters)
                show("classify_vertex_rows(chunk, [])", (lambda: T.classify_vertex_rows(chunk, set(), False)) if n_par >= 3 else (lambda: T.classify_vertex_rows(chunk, set())))
            show("take_vector_columns(chunk, [], undeclared=True)", (lambda: T.take_vector_columns(chunk, [], True)) if hasattr(T, "take_vector_columns") else None)

            def old_loop():  # the 26.11.1 per-value loop of _create_vertices_json_bulk for a row list without vectors
                for row in chunk:
                    if row:
                        for key, value in row.items():
                            if type(key) is not str:
                                return None
                            if not T.json_bulk_scalar_ok(value):
                                return None

            show("26.11.1 per-value loop (json_bulk_scalar_ok)", old_loop)
        else:
            rows, calls, warm = args.rows or 10000, args.calls or 1, args.warm if args.warm is not None else 1
            for t in ("ArticleW", "Article"):
                ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.vid INTEGER", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
            peak = {"anon": 0.0, "rss": 0.0, "stop": False}

            def sampler():
                while not peak["stop"]:
                    an, rs = status("RssAnon"), status("VmRSS")
                    peak["anon"] = max(peak["anon"], an)
                    peak["rss"] = max(peak["rss"], rs)
                    time.sleep(0.002)

            def load(t, n_calls, base):
                gbc = db.graph_batch(batch_size=rows, commit_every=rows, use_wal=True)
                gb = gbc.__enter__()
                try:
                    for k in range(n_calls):
                        mat = vec_matrix(np, base + k * rows, rows)
                        vids = list(range(base + k * rows, base + (k + 1) * rows))
                        rws = [{"vid": v, "embedding": a.to_java_float_array(mat[j])} for j, v in enumerate(vids)]
                        del mat
                        rids = gb.create_vertices(t, rws)
                        del rws
                        if len(rids) != rows:
                            raise RuntimeError(f"{len(rids)} rids, wanted {rows}")
                finally:
                    gbc.__exit__(None, None, None)

            load("ArticleW", warm, 10**9)
            gc.collect()
            time.sleep(0.5)
            with open("/proc/self/clear_refs", "w") as f:
                f.write("5")
            import jpype

            def jheap():
                rt = jpype.JClass("java.lang.Runtime").getRuntime()
                mx = jpype.JClass("java.lang.management.ManagementFactory")
                gcs = mx.getGarbageCollectorMXBeans()
                n = sum(int(g.getCollectionCount()) for g in gcs)
                return (int(rt.totalMemory() - rt.freeMemory()) / 1048576.0, int(rt.totalMemory()) / 1048576.0, n)

            jh0 = jheap()
            base_rss, base_anon = status("VmRSS"), status("RssAnon")
            peak["anon"], peak["rss"] = base_anon, base_rss
            th = threading.Thread(target=sampler, daemon=True)
            th.start()
            t0 = PC()
            load("Article", calls, 0)
            wall = PC() - t0
            peak["stop"] = True
            th.join()
            hwm, anon_end = status("VmHWM"), status("RssAnon")
            jh1 = jheap()
            n = db.query("sql", "select count(*) as c from Article").first().get("c")
            print(
                f"MEM base_rss_mib={base_rss:.1f} base_anon_mib={base_anon:.1f} hwm_mib={hwm:.1f} peak_rss_sampled_mib={peak['rss']:.1f} peak_anon_mib={peak['anon']:.1f} "
                f"anon_end_mib={anon_end:.1f} hwm_above_base_mib={hwm - base_rss:.1f} peak_anon_above_base_mib={peak['anon'] - base_anon:.1f} wall_s={wall:.4f} calls={calls} rows={rows} stored={n} "
                f"jheap_used_before={jh0[0]:.1f} jheap_used_after={jh1[0]:.1f} jheap_committed_before={jh0[1]:.1f} jheap_committed_after={jh1[1]:.1f} gc_count_during={jh1[2] - jh0[2]}"
            )
    finally:
        try:
            db.close()
        except Exception as exc:  # the teardown must not hide a result already printed
            print(f"RESULT close_error={exc!r}")


if __name__ == "__main__":
    main()

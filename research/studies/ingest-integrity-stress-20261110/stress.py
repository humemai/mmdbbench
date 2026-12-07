#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its N per path and wheel is quoted in arcadedb-python#336.
stress.py: ONE fresh process = CYCLES_PER_PROC randomized ingest cycles of ONE path on ONE wheel. A correctness study: no seconds are a result.
usage: python -I stress.py --tree DIR --wheel native|jvm --path P --proc I --cycles K --seed S --work DIR --out FILE.jsonl
       python -I stress.py --tree DIR --wheel W --replay CYCLE_SEED --work DIR       (one cycle, plan printed)
       python -I stress.py --selfcheck                                               (pure functions: digest, mutants, plans; no wheel)
A cycle: fresh database, ingest as the plan says, check, close, reopen from disk, check, delete. The check (count read three ways, digest read two ways, keys exactly once) is
the one of tests/ingest_integrity.py of arcadedb-python, written again here so the study imports nothing from the repo. One JSON line per cycle goes to --out.
"""
import argparse
import collections
import hashlib
import json
import os
import random
import shutil
import sys
import threading
import time

sys.dont_write_bytecode = True
MASK = (1 << 64) - 1
SCHEMA = {"k": "int", "val": "float", "flag": "bool", "txt": "str"}
PROPS = {"k": "LONG", "val": "DOUBLE", "flag": "BOOLEAN", "txt": "STRING"}
TS_SCHEMA = {"host": "str", "val": "float"}
EDGE_SCHEMA = {"a": "int", "b": "int", "w": "float"}
PATHS = ("many", "many_gen", "many_par", "cols", "cols_par", "arrow", "arrow_par", "df", "df_par", "vertices", "edges", "async_create", "async_create_par", "timeseries")
PARALLEL = ("many_par", "cols_par", "arrow_par", "df_par")
ASYNC = ("async_create", "async_create_par")
FAIL_PATHS = ("many", "cols")
BOUNDARY = (0, 1, 2, 255, 256, 257)


# ------------------------------------------------------------------------------------------------ pure functions (selfcheck)
def canon(kind, value):
    if value is None:
        return "N"
    if kind == "int":
        return "i%d" % int(value)
    if kind == "float":
        number = float(value)
        return "nan" if number != number else "f" + number.hex()
    if kind == "bool":
        return "b1" if value else "b0"
    if kind == "str":
        return "s" + str(value)
    raise ValueError(kind)


def row_hash(schema, row):
    parts = []
    for name in sorted(schema):
        text = canon(schema[name], row.get(name))
        parts.append("%s:%d:%s" % (name, len(text), text))
    return int.from_bytes(hashlib.blake2b("|".join(parts).encode("utf-8", "surrogatepass"), digest_size=8).digest(), "big")


def digest(schema, rows):
    count = total = mixed = 0
    for row in rows:
        h = row_hash(schema, row)
        count += 1
        total = (total + h) & MASK
        mixed ^= h
    return count, total, mixed


def make_rows(n, start=0):
    return [{"k": i, "val": (i * 37 % 1009) / 7.0 + i, "flag": i % 3 == 0, "txt": None if i % 7 == 3 else "row-%d-%s" % (i, "é" * (i % 4))} for i in range(start, start + n)]


def make_ts_rows(n):
    return [{"host": "h%d" % (i % 3), "val": float(i)} for i in range(n)]


def key_ok(schema, key, want_rows, rows):
    if key is None:
        return True
    kind = schema[key]
    wanted = collections.Counter(canon(kind, r.get(key)) for r in want_rows)
    stored = collections.Counter(canon(kind, r.get(key)) for r in rows)
    return wanted == stored


def make_plan(rng, path):
    r = rng.random()
    if r < 0.15:
        n = rng.choice(BOUNDARY)
    elif r < 0.45:
        n = rng.randint(3, 60)
    elif r < 0.80:
        n = rng.randint(61, 2000)
    elif r < 0.97:
        n = rng.randint(2001, 20000)
    else:
        n = rng.randint(20001, 60000)
    if path == "timeseries":
        n = max(n, 1)
    plan = {"path": path, "n": n, "chunk": rng.choice([None, 3, 7, 100, 1000]), "commit": rng.choice([1, 5, 100, 1000, 10000]), "async_commit": rng.choice([5, 100, 10240])}
    plan["threads"] = rng.choice([1, 1, 2, 3, 4]) if path in ("many", "many_gen", "cols", "arrow", "df") else 1  # one graph batch per database at a time: vertices and edges stay on one thread
    plan["shared_type"] = bool(path == "many" and plan["threads"] > 1 and rng.random() < 0.5)
    plan["fail"] = "none"
    if plan["threads"] == 1 and n >= 2:
        if path in FAIL_PATHS:
            plan["fail"] = rng.choice(["none", "none", "none", "none", "dup", "wrongtype"])
        elif path in PARALLEL:
            plan["fail"] = rng.choice(["none", "none", "none", "dup"])
    plan["fail_at"] = rng.randint(1, n - 1) if plan["fail"] != "none" else None
    return plan


def cycle_seed(seed, path, proc, cycle):
    return "%s:%s:%d:%d" % (seed, path, proc, cycle)


def selfcheck():
    rows = make_rows(40)
    assert digest(SCHEMA, rows) == digest(SCHEMA, list(reversed(rows)))
    assert digest(SCHEMA, rows) == digest(SCHEMA, [{k: v for k, v in r.items() if v is not None} for r in rows])
    for name, mutant in {
        "drop_last": lambda x: x[:-1],
        "dup_one": lambda x: x + [dict(x[5])],
        "alter": lambda x: [dict(r, val=r["val"] + 0.5) if i == 7 else r for i, r in enumerate(x)],
        "swap": lambda x: [dict(r, val=x[30]["val"]) if i == 3 else (dict(r, val=x[3]["val"]) if i == 30 else r) for i, r in enumerate(x)],
    }.items():
        assert digest(SCHEMA, mutant(rows)) != digest(SCHEMA, rows), name
    assert not key_ok(SCHEMA, "k", rows, rows + [dict(rows[0])])
    assert key_ok(SCHEMA, "k", rows, list(reversed(rows)))
    for path in PATHS:
        a = make_plan(random.Random(cycle_seed(1, path, 0, 3)), path)
        b = make_plan(random.Random(cycle_seed(1, path, 0, 3)), path)
        assert a == b, "a plan must be a pure function of its seed"
    sizes = collections.Counter()
    for c in range(3000):
        plan = make_plan(random.Random(cycle_seed(1, "many", 0, c)), "many")
        sizes[plan["n"]] += 1
        assert plan["fail"] == "none" or (plan["threads"] == 1 and 1 <= plan["fail_at"] < plan["n"])
    assert all(sizes[b] > 0 for b in BOUNDARY), sizes
    assert sum(1 for p in (make_plan(random.Random(cycle_seed(1, "many", 0, c)), "many") for c in range(3000)) if p["fail"] != "none") > 100
    print("selfcheck ok")


# ------------------------------------------------------------------------------------------------ the wheel
def load_wheel(tree, wheel):
    sys.path.insert(0, tree)
    import arcadedb

    assert arcadedb.__backend__ == wheel, (arcadedb.__backend__, wheel)
    assert os.path.realpath(arcadedb.__file__).startswith(os.path.realpath(tree)), arcadedb.__file__
    return arcadedb


def make_type(db, name, kind="DOCUMENT", buckets=None, unique=False):
    ddl = "CREATE %s TYPE %s" % (kind, name)
    if buckets:
        ddl += " BUCKETS %d" % buckets
    db.command("sql", ddl)
    for prop, declared in PROPS.items():
        db.command("sql", "CREATE PROPERTY %s.%s %s" % (name, prop, declared))
    if unique:
        db.command("sql", "CREATE INDEX ON %s (k) UNIQUE" % name)


def patch_chunks(arcadedb, chunk):
    """Set the chunk constants as the CI file does; returns the undo list."""
    undo = []
    if chunk is None:
        return undo

    def put(obj, attr):
        undo.append((obj, attr, getattr(obj, attr)))
        setattr(obj, attr, chunk)

    if arcadedb.__backend__ == "native":
        from arcadedb._native import database, extras

        put(database, "_INSERT_MANY_CHUNK")
        put(extras.NativeGraphBatch, "_BULK_CHUNK")
    else:
        from arcadedb import core

        put(core, "_INSERT_MANY_CHUNK")
        put(arcadedb.GraphBatch, "_BULK_CHUNK")
    return undo


def table_view(db, name, schema):
    names = list(schema)
    counts = [int(db.query("sql", "SELECT count(*) AS n FROM " + name).to_list()[0]["n"]), int(db.count_type(name))]
    listed = db.query("sql", "SELECT FROM " + name).to_list()
    iterated = [{n: r.get(n) for n in names} for r in db.query("sql", "SELECT FROM " + name)]
    counts.append(len(listed))
    return counts, [listed, iterated]


def edge_view(db, etype):
    counts = [int(db.query("sql", "SELECT count(*) AS n FROM " + etype).to_list()[0]["n"]), int(db.query("opencypher", "MATCH ()-[r:" + etype + "]->() RETURN count(r) AS c").to_list()[0]["c"])]
    rows = db.query("opencypher", "MATCH (a)-[r:" + etype + "]->(b) RETURN a.k AS a, b.k AS b, r.w AS w").to_list()
    return counts, [rows]


def check(view, schema, key, want_rows):
    counts, readers = view
    want = digest(schema, want_rows)
    return {
        "count": all(c == want[0] for c in counts),
        "digest": all(digest(schema, r) == want for r in readers),
        "keys": key_ok(schema, key, want_rows, readers[0]),
        "stored": counts[0],
    }


def merge(checks):
    out = {"count": True, "digest": True, "keys": True, "stored": 0}
    for c in checks:
        for k in ("count", "digest", "keys"):
            out[k] = out[k] and c[k]
        out["stored"] += c["stored"]
    out["ok"] = out["count"] and out["digest"] and out["keys"]
    return out


def run_threads(jobs):
    errors = []

    def run(job):
        try:
            job()
        except BaseException as exc:  # noqa: BLE001
            errors.append("%s: %s" % (type(exc).__name__, str(exc)[:300]))

    threads = [threading.Thread(target=run, args=(j,)) for j in jobs]
    for t in threads:
        t.start()
    for t in threads:
        t.join(600)
    if any(t.is_alive() for t in threads):
        errors.append("TimeoutError: a writer thread was still running after 600 s")
    return errors


class Mods:
    """numpy, pandas and pyarrow, imported once the wheel is on the path."""

    def __init__(self):
        import numpy
        import pandas
        import pyarrow

        self.np, self.pd, self.pa = numpy, pandas, pyarrow
        self.arrow_schema = pyarrow.schema([("k", pyarrow.int64()), ("val", pyarrow.float64()), ("flag", pyarrow.bool_()), ("txt", pyarrow.string())])

    def columns(self, rows):
        np = self.np
        return {"k": np.array([r["k"] for r in rows], dtype=np.int64), "val": np.array([r["val"] for r in rows], dtype=np.float64), "flag": np.array([r["flag"] for r in rows], dtype=np.bool_), "txt": [r["txt"] for r in rows]}

    def list_columns(self, rows):
        return {n: [r[n] for r in rows] for n in SCHEMA}

    def table(self, rows):
        return self.pa.Table.from_pylist(list(rows), schema=self.arrow_schema)

    def frame(self, rows):
        c = self.columns(rows)
        c["txt"] = self.pd.array(c["txt"], dtype="string")
        return self.pd.DataFrame(c)


def doc_of(db, name, row):
    doc = db.new_document(name)
    for key, value in row.items():
        if value is not None:
            doc.set(key, value)
    return doc


def ingest(path, db, name, rows, plan, mods, ex):
    c = plan["commit"]
    if path == "many":
        return db.insert_many(name, list(rows), commit_every=c)
    if path == "many_gen":
        return db.insert_many(name, (r for r in rows), commit_every=c)
    if path == "many_par":
        return db.insert_many(name, list(rows), parallel=True)
    if path == "cols":
        return db.insert_columns(name, mods.list_columns(rows) if plan["fail"] != "none" else mods.columns(rows), commit_every=c)
    if path == "cols_par":
        return db.insert_columns(name, mods.columns(rows), parallel=True)
    if path in ("arrow", "arrow_par"):
        return db.insert_arrow(name, mods.table(rows), batch_size=c, parallel=path == "arrow_par")
    if path in ("df", "df_par"):
        return db.insert_dataframe(name, mods.frame(rows), batch_size=c, parallel=path == "df_par")
    if path == "vertices":
        with db.graph_batch(commit_every=min(c, 10000), batch_size=min(c, 10000)) as batch:
            rids = batch.create_vertices(name, [dict(r) for r in rows])
        if len(rids) != len(rows) or len(set(rids)) != len(rids):
            raise AssertionError("create_vertices returned %d RIDs (%d distinct) for %d rows" % (len(rids), len(set(rids)), len(rows)))
        return len(rids)
    if path in ASYNC:
        for row in rows:
            ex.create_record(doc_of(db, name, row))
        ex.wait_completion()
        return len(rows)
    if path == "timeseries":
        np = mods.np
        ex.append_samples(name, (np.arange(len(rows), dtype=np.int64) + 1) * 1000, [r["host"] for r in rows], np.array([r["val"] for r in rows], dtype=np.float64))
        ex.wait_completion()
        return len(rows)
    raise ValueError(path)


def inject(rows, plan):
    """The rows the call is given: a duplicate key or a value the declared type refuses at fail_at."""
    sent = [dict(r) for r in rows]
    p = plan["fail_at"]
    if plan["fail"] == "dup":
        sent[p]["k"] = rows[0]["k"]
    elif plan["fail"] == "wrongtype":
        sent[p]["val"] = "not a number"
    return sent


def run_cycle(arcadedb, mods, plan, root):
    path, n = plan["path"], plan["n"]
    rec = {"plan": plan, "raised": None}
    undo = patch_chunks(arcadedb, plan["chunk"])
    shutil.rmtree(root, ignore_errors=True)
    db = arcadedb.create_database(root)
    try:
        threads = plan["threads"]
        schema, key = (TS_SCHEMA, "val") if path == "timeseries" else (SCHEMA, "k")
        if path == "timeseries":
            names = ["Ts0"]
            db.command("sql", "CREATE TIMESERIES TYPE Ts0 TIMESTAMP ts TAGS (host STRING) FIELDS (val DOUBLE) SHARDS 2")
            parts = [make_ts_rows(n)]
        elif plan["shared_type"]:
            names = ["T0"]
            make_type(db, "T0", buckets=4)
            parts = [make_rows(n // threads + (1 if t < n % threads else 0), start=sum(n // threads + (1 if u < n % threads else 0) for u in range(t))) for t in range(threads)]
        else:
            names = ["T%d" % t for t in range(threads)]
            kind = "VERTEX" if path == "vertices" else "DOCUMENT"
            buckets = 4 if path in PARALLEL or path == "async_create_par" else None
            for name in names:
                make_type(db, name, kind=kind, buckets=buckets, unique=plan["fail"] == "dup")
            parts = [make_rows(n // threads + (1 if t < n % threads else 0), start=sum(n // threads + (1 if u < n % threads else 0) for u in range(t)) * 1000) for t in range(threads)]
        if path == "edges":
            return run_edges(arcadedb, db, plan, rec, root)
        ex = None
        errors = []
        if path in PARALLEL or path in ASYNC or path == "timeseries":
            ex = db.async_executor()
            if path == "async_create":
                ex.set_parallel_level(1)
            elif path == "async_create_par":
                ex.set_parallel_level(4)
            ex.set_commit_every(plan["async_commit"] if path in PARALLEL or path == "timeseries" else min(plan["commit"], 10000))
            ex.on_error(errors.append)
        sent_parts = [inject(p, plan) if plan["fail"] != "none" else p for p in parts]
        sent_to = names * len(parts) if plan["shared_type"] else names

        def job(i):
            def run():
                if plan["shared_type"]:
                    db.run_in_transaction(lambda: ingest(path, db, sent_to[i], sent_parts[i], plan, mods, ex), retries=200, backoff_s=0.002)
                else:
                    ingest(path, db, sent_to[i], sent_parts[i], plan, mods, ex)

            return run

        t0 = time.perf_counter()
        errs = run_threads([job(i) for i in range(len(parts))]) if len(parts) > 1 else run_threads([job(0)])
        if ex is not None:
            try:
                ex.wait_completion()
                ex.close()
            except Exception as exc:  # noqa: BLE001
                errs.append("%s: %s" % (type(exc).__name__, str(exc)[:300]))
        rec["ingest_s"] = round(time.perf_counter() - t0, 3)
        rec["raised"] = errs[0] if errs else None
        rec["executor_errors"] = len(errors)
        c = plan["commit"]
        if plan["fail"] == "none":
            want = [r for p in parts for r in p]
            expected_raise = False
            exact = True
        elif path in PARALLEL:
            want, expected_raise, exact = [r for r in parts[0]], True, False
        else:
            want, expected_raise, exact = parts[0][: (plan["fail_at"] // c) * c], True, True
        rec["expected_raise"] = expected_raise
        rec["expected"] = len(want)

        def look(database):
            if exact:
                return merge([check(table_view(database, nm, schema), schema, key, [r for p, nm2 in zip(parts, sent_to) if nm2 == nm for r in (want if plan["fail"] != "none" else p)]) for nm in names])
            counts, readers = table_view(database, names[0], SCHEMA)
            keys = [int(r["k"]) for r in readers[0]]
            sent_keys = {r["k"] for r in want}
            ok = len(keys) == len(set(keys)) and set(keys) <= sent_keys and counts[0] == counts[1] == counts[2] == len(keys)
            return {"count": ok, "digest": ok, "keys": ok, "stored": counts[0], "ok": ok}

        after_call = look(db)
        db.close()
        db = arcadedb.open_database(root)
        after_reopen = look(db)
        if not exact:
            after_reopen["ok"] = after_reopen["ok"] and after_reopen["stored"] == after_call["stored"]
        rec["after_call"], rec["after_reopen"] = after_call, after_reopen
        return rec
    finally:
        for obj, attr, old in undo:
            setattr(obj, attr, old)
        try:
            if db.is_open():
                db.close()
        except Exception as exc:  # noqa: BLE001
            rec["close_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
        shutil.rmtree(root, ignore_errors=True)


def run_edges(arcadedb, db, plan, rec, root):
    n = plan["n"]
    nv = 1 + n % 97
    make_type(db, "Node", kind="VERTEX")
    with db.graph_batch(commit_every=1000, batch_size=1000) as batch:
        rids = batch.create_vertices("Node", make_rows(nv))
    db.command("sql", "CREATE EDGE TYPE Link")
    pairs = [(i % nv, (3 * i + 1) % nv) for i in range(n)]
    undo = patch_chunks(arcadedb, plan["chunk"])
    try:
        t0 = time.perf_counter()
        batch = db.graph_batch(commit_every=plan["commit"], batch_size=plan["commit"])
        try:
            batch.new_edges([rids[a] for a, _ in pairs], "Link", [rids[b] for _, b in pairs], properties=[{"w": i + 0.25} for i in range(n)])
        except Exception as exc:  # noqa: BLE001
            rec["raised"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        finally:
            try:
                batch.close()
            except Exception as exc:  # noqa: BLE001
                rec["raised"] = rec["raised"] or "%s: %s" % (type(exc).__name__, str(exc)[:300])
        rec["ingest_s"] = round(time.perf_counter() - t0, 3)
    finally:
        for obj, attr, old in undo:
            setattr(obj, attr, old)
    want = [{"a": a, "b": b, "w": i + 0.25} for i, (a, b) in enumerate(pairs)]
    rec["expected_raise"], rec["expected"], rec["executor_errors"] = False, n, 0
    after_call = merge([check(edge_view(db, "Link"), EDGE_SCHEMA, None, want)])
    db.close()
    db2 = arcadedb.open_database(root)
    try:
        after_reopen = merge([check(edge_view(db2, "Link"), EDGE_SCHEMA, None, want)])
    finally:
        db2.close()
    rec["after_call"], rec["after_reopen"] = after_call, after_reopen
    return rec


def classify(rec):
    ok = rec["after_call"]["ok"] and rec["after_reopen"]["ok"]
    if rec["expected_raise"]:
        return "clean" if (rec["raised"] and ok) else "outcome"
    if rec["raised"] or rec.get("executor_errors"):
        return "raised"
    return "clean" if ok else "silent"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree")
    ap.add_argument("--wheel", choices=("native", "jvm"))
    ap.add_argument("--path", choices=PATHS)
    ap.add_argument("--proc", type=int, default=0)
    ap.add_argument("--cycles", type=int, default=1)
    ap.add_argument("--seed", default="1")
    ap.add_argument("--work")
    ap.add_argument("--out")
    ap.add_argument("--replay")
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck()
        return 0
    arcadedb = load_wheel(a.tree, a.wheel)
    mods = Mods()
    if a.replay:
        seed, path, proc, cycle = a.replay.rsplit(":", 3)
        plan = make_plan(random.Random(a.replay), path)
        print(json.dumps(plan))
        rec = run_cycle(arcadedb, mods, plan, os.path.join(a.work, "replay"))
        rec["class"] = classify(rec)
        print(json.dumps(rec, indent=1, default=str))
        return 0
    os.makedirs(a.work, exist_ok=True)
    with open(a.out, "a") as out:
        for c in range(a.cycles):
            seed = cycle_seed(a.seed, a.path, a.proc, c)
            plan = make_plan(random.Random(seed), a.path)
            t0 = time.perf_counter()
            try:
                rec = run_cycle(arcadedb, mods, plan, os.path.join(a.work, "cycle"))
                rec["class"] = classify(rec)
            except Exception as exc:  # noqa: BLE001 - a harness failure is its own class, never a clean cycle
                rec = {"plan": plan, "class": "harness", "error": "%s: %s" % (type(exc).__name__, str(exc)[:400])}
            rec.update({"seed": seed, "wheel": a.wheel, "path": a.path, "proc": a.proc, "cycle": c, "cycle_s": round(time.perf_counter() - t0, 3)})
            out.write(json.dumps(rec, default=str) + "\n")
            out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())

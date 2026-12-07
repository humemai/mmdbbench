#!/usr/bin/env python3
"""Soak and leak harness for the native arcadedb wheel. One process, mixed workload, deterministic seed.

Variant A: one database open for the whole run (closed and reopened every --reopen-every rounds).
Variant B: a fresh open and close per round (short-lived use).

Every --sample-s seconds one JSON line goes to samples.jsonl (flushed and fsynced). See README.md for the pass rule.
Run it through run_all.sh (taskset, nice, systemd scope); python soak.py --help for the options.
"""
import argparse
import gc
import hashlib
import json
import os
import random
import re
import shutil
import signal
import sys
import time
import traceback
from datetime import datetime, timezone

import numpy as np

import arcadedb
from arcadedb._native import extras, lib

# ---- workload shape: every type is a sliding window of WINDOW_ROUNDS rounds, so the database size is flat once the window is full
WINDOW_ROUNDS = 60
DOCS_PER_ROUND = 200
NODES_PER_ROUND = 30
EDGES_PER_NODE = 3
VECS_PER_ROUND = 20
VEC_DIM = 16
ASYNC_RECORDS = 10  # create_record calls per round
ASYNC_COMMANDS = 10  # command calls per round
FIXED_QUERY = "SELECT count(*) AS c FROM Doc WHERE grp = 3"
FIXED_REPEATS = 10
MAX_DB_BYTES = 10 * 10**9
MIN_FREE_BYTES = 3 * 10**9


class SoakError(Exception):
    pass


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def vec_of(seed, vid):
    return np.random.RandomState((seed * 7919 + vid) % (2**32)).rand(VEC_DIM).astype("float32")


def expect(name, got, want):
    if got != want:
        raise SoakError(f"{name}: got {got!r}, expected {want!r}")


def window_rows(rnd, per_round):
    """Rows alive after round `rnd` finished: rounds rnd-WINDOW_ROUNDS+1 .. rnd."""
    return (min(rnd + 1, WINDOW_ROUNDS)) * per_round


def lo_id(rnd, per_round):
    """Smallest id that must still exist after round `rnd`."""
    return max(0, rnd - WINDOW_ROUNDS + 1) * per_round


# ---------------------------------------------------------------------------------------------------------------- database
def create_schema(db):
    cmds = [
        "CREATE DOCUMENT TYPE Doc",
        "CREATE PROPERTY Doc.id LONG",
        "CREATE PROPERTY Doc.grp INTEGER",
        "CREATE PROPERTY Doc.payload STRING",
        "CREATE INDEX ON Doc (id) UNIQUE",
        "CREATE INDEX ON Doc (grp) NOTUNIQUE",
        "CREATE VERTEX TYPE Node",
        "CREATE PROPERTY Node.id LONG",
        "CREATE INDEX ON Node (id) UNIQUE",
        "CREATE EDGE TYPE Link",
        "CREATE VERTEX TYPE Vec",
        "CREATE PROPERTY Vec.vid LONG",
        "CREATE PROPERTY Vec.emb ARRAY_OF_FLOATS",
        "CREATE INDEX ON Vec (vid) UNIQUE",
        "CREATE DOCUMENT TYPE AsyncDoc",
        "CREATE PROPERTY AsyncDoc.id LONG",
        "CREATE INDEX ON AsyncDoc (id) UNIQUE",
    ]
    for c in cmds:
        db.command("sql", c)
    db.create_vector_index("Vec", "emb", dimensions=VEC_DIM, id_property="vid")


class Session:
    """One open database plus what has to be redone after every open (functions, executor, vector index handle)."""

    def __init__(self, path, create):
        self.path = path
        self.db = arcadedb.create_database(path) if create else arcadedb.open_database(path)
        if create:
            create_schema(self.db)
        self.calls = 0  # how often the registered Python function ran
        self.vindex = self.db.schema.get_vector_index("Vec", "emb")
        if self.vindex is None:
            raise SoakError("vector index missing after open")
        self.fn_version = 0
        self.register_function()
        self.ex = self.db.async_executor().set_parallel_level(1).set_commit_every(1)

    def register_function(self):
        def py_tag(value):
            self.calls += 1
            return None if value is None else value[:8].upper()

        self.db.register_function("py_tag", py_tag, deterministic=True, replace=True)
        self.fn_version += 1

    def close(self):
        db, self.db = self.db, None
        if db is not None:
            db.close()


# ------------------------------------------------------------------------------------------------------------------ rounds
def do_round(s: Session, rnd: int, seed: int, rng: random.Random, state: dict):
    db = s.db
    t_round = time.perf_counter()

    # 1. documents: insert_many with the default commit size, then update and delete so the size stays flat
    base = rnd * DOCS_PER_ROUND
    rows = [
        {"id": base + i, "grp": (base + i) % 16, "payload": "p%032x" % rng.getrandbits(128), "ts": rnd}
        for i in range(DOCS_PER_ROUND)
    ]
    expect("insert_many", db.insert_many("Doc", rows), DOCS_PER_ROUND)
    with db.transaction():
        for _ in range(25):
            db.command("sql", "UPDATE Doc SET payload = ? WHERE id = ?", "u%032x" % rng.getrandbits(128), rng.randrange(lo_id(rnd, DOCS_PER_ROUND), base + DOCS_PER_ROUND))
        db.command("sql", "DELETE FROM Doc WHERE id < ?", lo_id(rnd, DOCS_PER_ROUND))

    # 2. graph: vertices and edges through graph_batch; the oldest rounds go away with their edges
    nbase = rnd * NODES_PER_ROUND
    prev = [r.get("r") for r in db.query("sql", "SELECT @rid AS r FROM Node WHERE id >= ? AND id < ?", nbase - NODES_PER_ROUND, nbase).to_list()] if rnd else []
    with db.graph_batch() as batch:
        new = batch.create_vertices("Node", [{"id": nbase + i, "w": rng.randrange(100)} for i in range(NODES_PER_ROUND)])
        pool = list(new) + list(prev)
        for a in new:
            for _ in range(EDGES_PER_NODE):
                b = rng.choice(pool)
                if b != a:
                    batch.new_edge(a, "Link", b, w=rng.randrange(10))
    with db.transaction():
        db.command("sql", "UPDATE Node SET w = ? WHERE id = ?", rng.randrange(100), rng.randrange(lo_id(rnd, NODES_PER_ROUND), nbase + NODES_PER_ROUND))
        db.command("sql", "DELETE FROM Node WHERE id < ?", lo_id(rnd, NODES_PER_ROUND))

    # 3. vector index: insert, delete the oldest, search; the hit rate on a stored vector is counted, not asserted (approximate search)
    vbase = rnd * VECS_PER_ROUND
    db.insert_many("Vec", [{"vid": vbase + i, "emb": vec_of(seed, vbase + i).tolist()} for i in range(VECS_PER_ROUND)])
    with db.transaction():
        db.command("sql", "DELETE FROM Vec WHERE vid < ?", lo_id(rnd, VECS_PER_ROUND))
    target = vbase + rng.randrange(VECS_PER_ROUND)
    hits = s.vindex.find_nearest(vec_of(seed, target).tolist(), k=5) or []
    if not hits:
        raise SoakError("vector search returned nothing")
    state["vec_queries"] += 1
    state["vec_self_hits"] += int(any(h[0].get("vid") == target for h in hits))

    # 4. SQL and Cypher queries
    for _ in range(10):
        i = rng.randrange(lo_id(rnd, DOCS_PER_ROUND), base + DOCS_PER_ROUND)
        expect("sql point", len(db.query("sql", "SELECT FROM Doc WHERE id = ?", i).to_list()), 1)
    scan = db.query("sql", "SELECT count(*) AS c FROM Doc WHERE payload LIKE 'u%'").first().get("c")
    if scan < 0:
        raise SoakError("scan count negative")
    nid = rng.randrange(lo_id(rnd, NODES_PER_ROUND), nbase + NODES_PER_ROUND)
    db.query("sql", "SELECT expand(out('Link').out('Link')) FROM Node WHERE id = ?", nid).to_list()
    agg = db.query("sql", "SELECT grp, count(*) AS c FROM Doc GROUP BY grp").to_list()
    expect("sql aggregate", sum(r.get("c") for r in agg), window_rows(rnd, DOCS_PER_ROUND))
    expect("cypher point", len(db.query("opencypher", "MATCH (n:Node) WHERE n.id = $id RETURN n.id AS id", {"id": nid}).to_list()), 1)
    db.query("opencypher", "MATCH (a:Node)-[:Link]->()-[:Link]->(c) WHERE a.id = $id RETURN count(c) AS c", {"id": nid}).to_list()
    expect("cypher aggregate", db.query("opencypher", "MATCH (n:Node) RETURN count(n) AS c").first().get("c"), window_rows(rnd, NODES_PER_ROUND))

    # 5. registered Python function called from SQL (re-registered with replace=True every 5th round)
    if rnd % 5 == 4:
        s.register_function()
    before = s.calls
    got = db.query("sql", "SELECT py_tag(payload) AS t FROM Doc WHERE id >= ? LIMIT 100", lo_id(rnd, DOCS_PER_ROUND)).to_list()
    expect("function calls", s.calls - before, len(got))
    if got:
        state["fn_calls"] += len(got)

    # 6. async executor: create_record, command, transaction, each with callbacks; a failing command every 10th round
    abase = rnd * (ASYNC_RECORDS + ASYNC_COMMANDS + 1)
    seen = {"rec": 0, "cmd": 0, "tx_ok": 0, "err": 0, "ex_ok": 0, "ex_err": 0}
    ex = s.ex
    ex.on_ok(lambda: seen.__setitem__("ex_ok", seen["ex_ok"] + 1))
    ex.on_error(lambda e: seen.__setitem__("ex_err", seen["ex_err"] + 1))
    for i in range(ASYNC_RECORDS):
        d = db.new_document("AsyncDoc")
        d.set("id", abase + i)
        ex.create_record(d, callback=lambda rec: seen.__setitem__("rec", seen["rec"] + 1), error_callback=lambda e: seen.__setitem__("err", seen["err"] + 1))
    for i in range(ASYNC_COMMANDS):
        ex.command("sql", "INSERT INTO AsyncDoc SET id = :id", callback=lambda r: seen.__setitem__("cmd", seen["cmd"] + 1), error_callback=lambda e: seen.__setitem__("err", seen["err"] + 1), id=abase + ASYNC_RECORDS + i)
    ex.transaction(
        lambda: db.command("sql", "INSERT INTO AsyncDoc SET id = ?", abase + ASYNC_RECORDS + ASYNC_COMMANDS),
        ok_callback=lambda: seen.__setitem__("tx_ok", seen["tx_ok"] + 1),
        error_callback=lambda e: seen.__setitem__("err", seen["err"] + 1),
    )
    want_err = 0
    if rnd % 10 == 0 and rnd > 0:
        ex.command("sql", "INSERT INTO AsyncDoc SET id = :id", error_callback=lambda e: seen.__setitem__("err", seen["err"] + 1), id=abase)  # duplicate key
        want_err = 1
    ex.wait_completion()
    state["async_expected_err"] += want_err
    expect("async create_record callbacks", seen["rec"], ASYNC_RECORDS)
    expect("async command callbacks", seen["cmd"], ASYNC_COMMANDS)
    expect("async transaction ok callback", seen["tx_ok"], 1)
    expect("async error callbacks", seen["err"], want_err)
    with db.transaction():
        db.command("sql", "DELETE FROM AsyncDoc WHERE id < ?", lo_id(rnd, ASYNC_RECORDS + ASYNC_COMMANDS + 1))
    expect("AsyncDoc rows", db.count_type("AsyncDoc"), window_rows(rnd, ASYNC_RECORDS + ASYNC_COMMANDS + 1))

    # 7. exact sizes: a leak of rows shows here as an error, a flat size is part of the pass rule
    expect("Doc rows", db.count_type("Doc"), window_rows(rnd, DOCS_PER_ROUND))
    expect("Node rows", db.count_type("Node"), window_rows(rnd, NODES_PER_ROUND))
    expect("Vec rows", db.count_type("Vec"), window_rows(rnd, VECS_PER_ROUND))

    return time.perf_counter() - t_round


def fixed_query(s: Session, lat: list):
    for _ in range(FIXED_REPEATS):
        t = time.perf_counter()
        n = s.db.query("sql", FIXED_QUERY).first().get("c")
        lat.append((time.perf_counter() - t) * 1000.0)
        if n <= 0:
            raise SoakError("fixed query counted 0 rows")


# --------------------------------------------------------------------------------------------------------------- sampling
def proc_status():
    out = {}
    with open("/proc/self/status") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("VmRSS", "RssAnon", "RssFile", "VmHWM", "VmSwap", "VmSize", "Threads"):
                out[k] = int(v.split()[0])
    return out


def dir_stats(path):
    total = files = wal = 0
    for root, _, names in os.walk(path):
        for n in names:
            try:
                sz = os.path.getsize(os.path.join(root, n))
            except OSError:
                continue
            total += sz
            files += 1
            if n.endswith(".wal") or ".wal" in n:
                wal += sz
    return total, files, wal


HEAP_RE = re.compile(rb"heap=([0-9.]+)/([0-9.]+)MB")


def log_heap(log_path):
    """Heap used/max (MB) from the last engine log line that carries it (the vector index logs it); None when the log has none."""
    if not log_path or not os.path.exists(log_path):
        return None, None
    with open(log_path, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 262144))
        m = HEAP_RE.findall(f.read())
    return (float(m[-1][0]), float(m[-1][1])) if m else (None, None)


def percentile(xs, q):
    return float(np.percentile(xs, q)) if xs else None


class Recorder:
    def __init__(self, outdir, variant, db_path, log_path, t0, planned_s):
        self.outdir, self.variant, self.db_path, self.log_path, self.t0, self.planned_s = outdir, variant, db_path, log_path, t0, planned_s
        self.f = open(os.path.join(outdir, "samples.jsonl"), "a")
        self.ef = open(os.path.join(outdir, "errors.jsonl"), "a")
        self.qlat, self.rlat = [], []
        self.errors = 0

    def error(self, rnd, exc):
        self.errors += 1
        self.ef.write(json.dumps({"t": utc(), "round": rnd, "error": repr(exc), "trace": traceback.format_exc()}) + "\n")
        self.ef.flush()
        os.fsync(self.ef.fileno())

    def sample(self, rnd, state):
        gc.collect()
        st = proc_status()
        total, files, wal = dir_stats(self.db_path)
        try:
            d = lib.diag()
        except Exception as e:  # keep the sample; the error shows in the field
            d = {"diag_error": repr(e)}
        used, mx = log_heap(self.log_path)
        rec = {
            "t": utc(),
            "elapsed_s": round(time.monotonic() - self.t0, 1),
            "variant": self.variant,
            "rounds": rnd,
            "rss_kb": st.get("VmRSS"),
            "rss_anon_kb": st.get("RssAnon"),
            "rss_file_kb": st.get("RssFile"),
            "rss_hwm_kb": st.get("VmHWM"),
            "swap_kb": st.get("VmSwap"),
            "vsz_kb": st.get("VmSize"),
            "threads": st.get("Threads"),
            "fds": len(os.listdir("/proc/self/fd")),
            "py_objects": len(gc.get_objects()),
            "callbacks": len(extras._callbacks),
            "db_bytes": total,
            "db_files": files,
            "db_wal_bytes": wal,
            "diag_max_heap": d.get("max_heap"),
            "diag_cpus": d.get("cpus"),
            "diag_ok": d.get("ok"),
            "log_heap_used_mb": used,
            "log_heap_max_mb": mx,
            "q_p50_ms": percentile(self.qlat, 50),
            "q_p99_ms": percentile(self.qlat, 99),
            "q_n": len(self.qlat),
            "round_p50_s": percentile(self.rlat, 50),
            "round_p99_s": percentile(self.rlat, 99),
            "rounds_in_sample": len(self.rlat),
            "errors": self.errors,
            "vec_queries": state["vec_queries"],
            "vec_self_hits": state["vec_self_hits"],
            "fn_calls": state["fn_calls"],
            "opens": state["opens"],
        }
        self.qlat, self.rlat = [], []
        self.f.write(json.dumps(rec) + "\n")
        self.f.flush()
        os.fsync(self.f.fileno())
        tmp = os.path.join(self.outdir, "checkpoint.json.tmp")
        with open(tmp, "w") as c:
            json.dump({"status": "running", **rec}, c)
        os.replace(tmp, os.path.join(self.outdir, "checkpoint.json"))
        return rec


# -------------------------------------------------------------------------------------------------------------------- main
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["A", "B"], required=True)
    ap.add_argument("--seconds", type=float, required=True, help="planned run length")
    ap.add_argument("--sample-s", type=float, default=60.0)
    ap.add_argument("--seed", type=int, default=20261026)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--db-path", required=True)
    ap.add_argument("--reopen-every", type=int, default=40, help="variant A: close and reopen every N rounds")
    ap.add_argument("--wheel", default="")
    ap.add_argument("--head", default="")
    ap.add_argument("--log", default="", help="stdout/stderr file of this process (read for the engine's heap lines)")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    if os.path.exists(a.db_path):
        shutil.rmtree(a.db_path)
    os.makedirs(os.path.dirname(a.db_path), exist_ok=True)
    for stale in ("DONE", "samples.jsonl", "errors.jsonl", "checkpoint.json"):
        p = os.path.join(a.outdir, stale)
        if os.path.exists(p):
            os.remove(p)

    stop = {"sig": None}
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda n, f: stop.__setitem__("sig", n))

    t0 = time.monotonic()
    rec = Recorder(a.outdir, a.variant, a.db_path, a.log, t0, a.seconds)
    try:
        cg = open("/proc/self/cgroup").read().strip()
        cgmax = None
        for line in cg.splitlines():
            p = "/sys/fs/cgroup" + line.split("::")[-1] + "/memory.max"
            if os.path.exists(p):
                cgmax = open(p).read().strip()
    except Exception:
        cg, cgmax = None, None
    meta = {
        "started": utc(), "variant": a.variant, "planned_s": a.seconds, "sample_s": a.sample_s, "seed": a.seed,
        "reopen_every": a.reopen_every if a.variant == "A" else 1,
        "arcadedb": arcadedb.__version__, "backend": arcadedb.__backend__, "engine": arcadedb.ENGINE_VERSION, "source_commit": arcadedb.SOURCE_COMMIT,
        "wheel": os.path.basename(a.wheel), "wheel_sha256": sha256(a.wheel) if a.wheel else None, "main_head_commit": a.head,
        "python": sys.version.split()[0], "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0), "cgroup": cg, "cgroup_memory_max": cgmax,
        "diag_at_start": lib.diag(), "pid": os.getpid(),
        "shape": {"window_rounds": WINDOW_ROUNDS, "docs": DOCS_PER_ROUND, "nodes": NODES_PER_ROUND, "edges_per_node": EDGES_PER_NODE, "vecs": VECS_PER_ROUND, "dim": VEC_DIM},
    }
    with open(os.path.join(a.outdir, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)

    state = {"vec_queries": 0, "vec_self_hits": 0, "fn_calls": 0, "async_expected_err": 0, "opens": 0}
    s = None
    rnd = 0
    consecutive = 0
    status = "complete"
    ns = {"next": t0, "abort": None}

    def due():
        return time.monotonic() >= ns["next"]

    def take(r):
        out = rec.sample(r, state)
        ns["next"] += a.sample_s
        free = shutil.disk_usage(os.path.dirname(a.db_path)).free
        if out["db_bytes"] > MAX_DB_BYTES or free < MIN_FREE_BYTES:  # a guard for the disk, and itself a finding: the working set is bounded
            ns["abort"] = f"disk guard: db_bytes={out['db_bytes']} free={free}"

    try:
        while time.monotonic() - t0 < a.seconds and stop["sig"] is None and ns["abort"] is None:
            try:
                if s is None:
                    s = Session(a.db_path, create=(rnd == 0 and state["opens"] == 0))
                    state["opens"] += 1
                rng = random.Random(f"{a.seed}:{rnd}")
                rec.rlat.append(do_round(s, rnd, a.seed, rng, state))
                fixed_query(s, rec.qlat)
                rnd += 1
                consecutive = 0
                if a.variant == "A" and due():  # A is sampled with the database open, B after the close
                    take(rnd)
                if a.variant == "B" or rnd % a.reopen_every == 0:
                    s.close()
                    s = None
            except Exception as e:
                rec.error(rnd, e)
                consecutive += 1
                print(f"ROUND {rnd} ERROR {e!r}", file=sys.stderr, flush=True)
                try:
                    if s is not None:
                        s.close()
                except Exception:
                    pass
                s = None
                rnd += 1  # the failed round's rows may be partly there; the exact-count checks will keep failing and the run aborts
                if consecutive >= 5:
                    status = "aborted"
                    break
            if due():
                take(rnd)
        if stop["sig"] is not None:
            status = "terminated"
        if ns["abort"]:
            status = "aborted"
            rec.error(rnd, SoakError(ns["abort"]))
    except BaseException as e:
        rec.error(rnd, e)
        status = "crashed"
    finally:
        try:
            if s is not None:
                s.close()
        except Exception as e:
            rec.error(rnd, e)
        try:
            rec.sample(rnd, state)
        except Exception:
            pass
        done = {"status": status, "variant": a.variant, "rounds": rnd, "errors": rec.errors, "elapsed_s": round(time.monotonic() - t0, 1), "ended": utc(),
                "async_expected_err": state["async_expected_err"]}
        with open(os.path.join(a.outdir, "DONE"), "w") as f:
            json.dump(done, f)
        print("DONE", json.dumps(done), flush=True)
    sys.exit(0 if status == "complete" and rec.errors == 0 else 1)


if __name__ == "__main__":
    main()

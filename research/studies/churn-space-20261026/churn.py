#!/usr/bin/env python3
"""Churn repro: a flat live set (sliding window of 60 rounds), insert + delete every round, one database kept open.

Records once per sample interval (default 60 s): the size of every bucket file grouped by type, the other files (indexes, dictionary),
the live record counts, and the time of a fixed edge-touching query and of type scans. One JSON line per sample.

  churn.py --mode MODE --db-path DIR --out FILE.jsonl [--seconds 240] [--sample-s 60] [--keep]

MODE = <insert path>-<delete path>:
  docs-doc          documents only: insert_many 200 + update 25 + DELETE FROM Doc WHERE id < lo            (no edges at all)
  gb-node           graph_batch vertices + edges with a property; DELETE FROM Node WHERE id < lo            (the soak's path)
  gb-edgefirst      same inserts; edges deleted explicitly first (DELETE FROM Link ...), then the vertices
  gbnp-node         graph_batch, edges WITHOUT properties; DELETE FROM Node
  sql-node          vertices and edges through SQL CREATE VERTEX / CREATE EDGE (property w); DELETE FROM Node
  sql-edgefirst     same inserts; edges first, then the vertices
"""
import argparse
import json
import os
import random
import re
import shutil
import statistics
import sys
import time

import arcadedb

WINDOW = 60  # rounds kept alive
DOCS = 200  # documents per round
NODES = 30  # vertices per round
EPN = 3  # edges attempted per new vertex (about 90 per round)


def lo_id(rnd, per_round):
    return max(0, rnd - WINDOW + 1) * per_round


def sql(db, text, *args):
    return db.command("sql", text, *args)


def create_schema(db, mode):
    if mode.startswith("docs"):
        for c in ("CREATE DOCUMENT TYPE Doc", "CREATE PROPERTY Doc.id LONG", "CREATE PROPERTY Doc.grp INTEGER",
                  "CREATE PROPERTY Doc.payload STRING", "CREATE INDEX ON Doc (id) UNIQUE", "CREATE INDEX ON Doc (grp) NOTUNIQUE"):
            sql(db, c)
    else:
        for c in ("CREATE VERTEX TYPE Node", "CREATE PROPERTY Node.id LONG", "CREATE INDEX ON Node (id) UNIQUE", "CREATE EDGE TYPE Link"):
            sql(db, c)


# ---------------------------------------------------------------------------------------------------------------- one round
def round_docs(db, rnd, rng):
    base = rnd * DOCS
    rows = [{"id": base + i, "grp": (base + i) % 16, "payload": "p%032x" % rng.getrandbits(128)} for i in range(DOCS)]
    assert db.insert_many("Doc", rows) == DOCS
    with db.transaction():
        for _ in range(25):
            sql(db, "UPDATE Doc SET payload = ? WHERE id = ?", "u%032x" % rng.getrandbits(128), rng.randrange(lo_id(rnd, DOCS), base + DOCS))
        sql(db, "DELETE FROM Doc WHERE id < ?", lo_id(rnd, DOCS))


def round_graph(db, rnd, rng, ins, dele):
    nbase = rnd * NODES
    lo = lo_id(rnd, NODES)
    if ins in ("gb", "gbnp"):
        prev = [r.get("r") for r in db.query("sql", "SELECT @rid AS r FROM Node WHERE id >= ? AND id < ?", nbase - NODES, nbase).to_list()] if rnd else []
        with db.graph_batch() as batch:
            new = batch.create_vertices("Node", [{"id": nbase + i, "w": rng.randrange(100)} for i in range(NODES)])
            pool = list(new) + list(prev)
            for a in new:
                for _ in range(EPN):
                    b = rng.choice(pool)
                    if b != a:
                        if ins == "gb":
                            batch.new_edge(a, "Link", b, w=rng.randrange(10))
                        else:
                            batch.new_edge(a, "Link", b)
    else:  # plain SQL, one transaction per round
        with db.transaction():
            for i in range(NODES):
                sql(db, "CREATE VERTEX Node SET id = ?, w = ?", nbase + i, rng.randrange(100))
            pool = range(nbase - NODES if rnd else nbase, nbase + NODES)
            for a in range(nbase, nbase + NODES):
                for _ in range(EPN):
                    b = rng.choice(pool)
                    if b != a:
                        sql(db, "CREATE EDGE Link FROM (SELECT FROM Node WHERE id = ?) TO (SELECT FROM Node WHERE id = ?) SET w = ?", a, b, rng.randrange(10))
    if lo == 0:
        return
    with db.transaction():
        if dele == "edgefirst":
            sql(db, "DELETE FROM Link WHERE out.id < ? OR in.id < ?", lo, lo)
        sql(db, "DELETE FROM Node WHERE id < ?", lo)


# ------------------------------------------------------------------------------------------------------------------ sampling
BUCKET_RE = re.compile(r"^(?P<bucket>.+)\.(?P<fid>\d+)\.(?P<ps>\d+)\.v\d+\.bucket$")


def dir_sizes(path):
    """MiB per type for bucket files (type = bucket name without the _<n> suffix), plus the other files."""
    buckets, other, wal, total = {}, 0, 0, 0
    big = {}
    for n in os.listdir(path):
        p = os.path.join(path, n)
        if not os.path.isfile(p):
            continue
        sz = os.path.getsize(p)
        total += sz
        m = BUCKET_RE.match(n)
        if m:
            t = m.group("bucket").rsplit("_", 1)[0]
            buckets[t] = buckets.get(t, 0) + sz
        elif ".wal" in n:
            wal += sz
        else:
            other += sz
        if sz >= 2**20:
            big[n] = round(sz / 2**20, 1)
    mib = lambda b: round(b / 2**20, 2)  # noqa: E731
    return {"bucket_mib": {k: mib(v) for k, v in sorted(buckets.items())}, "other_files_mib": mib(other), "wal_mib": mib(wal), "total_mib": mib(total), "files_ge_1mib": big}


def p50_ms(fn, n=5):
    xs = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        xs.append((time.perf_counter() - t) * 1000.0)
    return round(statistics.median(xs), 3)


def sample(db, path, mode, rnd, t0, rounds_in_win, rlat):
    rec = {"t_s": round(time.monotonic() - t0, 1), "rounds": rnd, "rounds_in_interval": rounds_in_win,
           "round_p50_s": round(statistics.median(rlat), 4) if rlat else None}
    rec.update(dir_sizes(path))
    if mode.startswith("docs"):
        rec["live"] = {"Doc": db.count_type("Doc")}
        rec["q_index_ms"] = p50_ms(lambda: db.query("sql", "SELECT count(*) AS c FROM Doc WHERE grp = 3").first().get("c"))  # the soak's fixed query
        rec["q_scan_doc_ms"] = p50_ms(lambda: db.query("sql", "SELECT count(*) AS c FROM Doc WHERE payload LIKE 'u%'").first().get("c"))
    else:
        rec["live"] = {"Node": db.count_type("Node"), "Link": db.count_type("Link")}
        nid = lo_id(rnd, NODES) + 7  # a live vertex near the oldest end of the window (the shape is fixed, the id moves with the window)
        rec["q_edge2hop_ms"] = p50_ms(lambda: db.query("sql", "SELECT expand(out('Link').out('Link')) FROM Node WHERE id = ?", nid).to_list())
        rec["q_scan_node_ms"] = p50_ms(lambda: db.query("sql", "SELECT count(*) AS c FROM Node WHERE w >= 0").first().get("c"))
        rec["q_scan_link_ms"] = p50_ms(lambda: db.query("sql", "SELECT count(*) AS c FROM Link WHERE w >= 0").first().get("c"))
        rec["q_count_link_ms"] = p50_ms(lambda: db.query("sql", "SELECT count(*) AS c FROM Link").first().get("c"))
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True)
    ap.add_argument("--db-path", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=240)
    ap.add_argument("--sample-s", type=float, default=60)
    ap.add_argument("--seed", type=int, default=20261026)
    ap.add_argument("--nodes", type=int, default=30, help="vertices per round (about 3 edges each); default 30")
    ap.add_argument("--keep", action="store_true", help="leave the closed database directory in place (for remedy tests)")
    a = ap.parse_args()
    global NODES
    NODES = a.nodes
    ins, dele = a.mode.split("-")
    if os.path.exists(a.db_path):
        shutil.rmtree(a.db_path)
    os.makedirs(os.path.dirname(os.path.abspath(a.db_path)), exist_ok=True)
    out = open(a.out, "w")

    def emit(obj):
        out.write(json.dumps(obj) + "\n")
        out.flush()

    db = arcadedb.create_database(a.db_path)
    create_schema(db, a.mode)
    emit({"meta": {"mode": a.mode, "backend": arcadedb.__backend__, "version": arcadedb.__version__, "engine": getattr(arcadedb, "ENGINE_VERSION", None),
                   "source_commit": getattr(arcadedb, "SOURCE_COMMIT", None), "python": sys.version.split()[0], "affinity": sorted(os.sched_getaffinity(0)),
                   "window_rounds": WINDOW, "nodes": a.nodes, "docs_per_round": DOCS, "nodes_per_round": NODES, "edge_attempts_per_node": EPN, "seed": a.seed}})
    t0 = time.monotonic()
    nxt = t0 + a.sample_s
    rnd, last_rnd, rlat = 0, 0, []
    try:
        while time.monotonic() - t0 < a.seconds:
            rng = random.Random(f"{a.seed}:{rnd}")
            t = time.perf_counter()
            if ins == "docs":
                round_docs(db, rnd, rng)
            else:
                round_graph(db, rnd, rng, ins, dele)
            rlat.append(time.perf_counter() - t)
            rnd += 1
            if time.monotonic() >= nxt:
                emit(sample(db, a.db_path, a.mode, rnd, t0, rnd - last_rnd, rlat))
                nxt += a.sample_s
                last_rnd, rlat = rnd, []
        emit({"final": sample(db, a.db_path, a.mode, rnd, t0, rnd - last_rnd, rlat)})
    finally:
        db.close()
        out.close()
    if not a.keep:
        shutil.rmtree(a.db_path, ignore_errors=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Remedy tests on the database a `churn.py --keep` run left behind (mode gb-node: graph_batch edges, DELETE FROM Node).

  remedy.py --db KEPT_DB_DIR --rounds N --work WORKDIR --out FILE.jsonl [--more 600]

N = rounds the kept run finished (the last `final.rounds` line of its jsonl). Every branch starts from a fresh copy of the kept database, so the
branches do not influence each other. A record is written after each step: file sizes at rest (the database is closed and reopened first), live
counts, and the same queries as churn.py.

  baseline      the kept database as it is
  A-sql         MORE more rounds of the same flat churn, edges inserted with SQL CREATE EDGE instead of graph_batch (does the SQL path reuse the room?)
  B-checkfix    CHECK DATABASE FIX COMPRESS (what the engine ships for page compression), then the sizes
  C-gb          MORE more rounds with graph_batch again (control: the growth continues)
  D-export      EXPORT DATABASE to a jsonl.tgz and IMPORT DATABASE into a fresh database (the rebuild)
  E-copy        a fresh database + SQL INSERT/CREATE EDGE of the live vertices and edges (a rebuild by hand)
"""
import argparse
import json
import os
import random
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arcadedb  # noqa: E402
import churn  # noqa: E402

SEED = 20261026


def snap(path, label, rnd, extra=None):
    """Close-and-reopen is the caller's job; this opens the database read-write, measures, closes."""
    db = arcadedb.open_database(path)
    try:
        rec = churn.sample(db, path, "gb-node", rnd, time.monotonic(), 0, [])
    finally:
        db.close()
    rec.pop("t_s", None)
    rec = {"step": label, **rec}
    if extra:
        rec.update(extra)
    return rec


def rounds(path, start, n, ins):
    db = arcadedb.open_database(path)
    t = time.perf_counter()
    try:
        for r in range(start, start + n):
            churn.round_graph(db, r, random.Random(f"{SEED}:{r}"), ins, "node")
    finally:
        db.close()
    return {"rounds_run": n, "seconds": round(time.perf_counter() - t, 2), "insert_path": ins}


def fresh_copy(src, dst):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--rounds", type=int, required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--more", type=int, default=600)
    a = ap.parse_args()
    churn.NODES = 30
    n0 = a.rounds
    os.makedirs(a.work, exist_ok=True)
    out = open(a.out, "w")

    def emit(rec):
        rec["backend"] = arcadedb.__backend__
        out.write(json.dumps(rec) + "\n")
        out.flush()

    emit(snap(a.db, "baseline", n0))

    # A: SQL insert path on the leaky file
    p = fresh_copy(a.db, os.path.join(a.work, "A"))
    ex = rounds(p, n0, a.more, "sql")
    emit(snap(p, "A-sql after %d rounds" % a.more, n0 + a.more, ex))

    # B: CHECK DATABASE FIX COMPRESS
    p = fresh_copy(a.db, os.path.join(a.work, "B"))
    db = arcadedb.open_database(p)
    t = time.perf_counter()
    err = None
    try:
        res = db.command("sql", "CHECK DATABASE FIX COMPRESS").to_list()
        summary = json.dumps([r.to_dict() for r in res], default=str)[:600]
    except Exception as e:  # keep going, the error is the finding
        err, summary = repr(e)[:300], None
    sec = round(time.perf_counter() - t, 2)
    db.close()
    emit(snap(p, "B-CHECK DATABASE FIX COMPRESS", n0, {"seconds": sec, "error": err, "result": summary}))

    # C: control, graph_batch again
    p = fresh_copy(a.db, os.path.join(a.work, "C"))
    ex = rounds(p, n0, a.more, "gb")
    emit(snap(p, "C-gb after %d more rounds" % a.more, n0 + a.more, ex))

    # D: EXPORT DATABASE + IMPORT DATABASE
    p = fresh_copy(a.db, os.path.join(a.work, "D-src"))
    exp = os.path.join(a.work, "D-export.jsonl.tgz")
    if os.path.exists(exp):
        os.remove(exp)
    dst = os.path.join(a.work, "D-new")
    if os.path.exists(dst):
        shutil.rmtree(dst)
    err = None
    t = time.perf_counter()
    try:
        db = arcadedb.open_database(p)
        db.command("sql", "EXPORT DATABASE file://" + exp + " FORMAT jsonl OVERWRITE TRUE").to_list()
        db.close()
        nd = arcadedb.create_database(dst)
        nd.command("sql", "IMPORT DATABASE file://" + exp).to_list()
        nd.close()
    except Exception as e:
        err = repr(e)[:400]
    sec = round(time.perf_counter() - t, 2)
    if os.path.isdir(dst):
        try:
            emit(snap(dst, "D-export+import", n0, {"seconds": sec, "error": err, "export_mib": round(os.path.getsize(exp) / 2**20, 2) if os.path.exists(exp) else None}))
        except Exception as e:
            emit({"step": "D-export+import", "seconds": sec, "error": err, "snap_error": repr(e)[:300]})
    else:
        emit({"step": "D-export+import", "seconds": sec, "error": err})

    # E: rebuild by hand: new database, same schema, copy vertices and edges with SQL in one transaction
    src_db = arcadedb.open_database(a.db)
    dst = os.path.join(a.work, "E-new")
    if os.path.exists(dst):
        shutil.rmtree(dst)
    t = time.perf_counter()
    nd = arcadedb.create_database(dst)
    churn.create_schema(nd, "gb-node")
    nodes = src_db.query("sql", "SELECT id, w FROM Node").to_list()
    edges = src_db.query("sql", "SELECT out.id AS a, in.id AS b, w FROM Link").to_list()
    with nd.transaction():
        for r in nodes:
            nd.command("sql", "CREATE VERTEX Node SET id = ?, w = ?", r.get("id"), r.get("w"))
        for r in edges:
            nd.command("sql", "CREATE EDGE Link FROM (SELECT FROM Node WHERE id = ?) TO (SELECT FROM Node WHERE id = ?) SET w = ?", r.get("a"), r.get("b"), r.get("w"))
    sec = round(time.perf_counter() - t, 2)
    nd.close()
    src_db.close()
    emit(snap(dst, "E-rebuild by SQL copy", n0, {"seconds": sec, "nodes": len(nodes), "edges": len(edges)}))
    out.close()


if __name__ == "__main__":
    main()

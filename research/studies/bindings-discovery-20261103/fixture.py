#!/usr/bin/env python3
"""REMOVE WHEN: the discovery pass D-2/D-3 (BACKLOG-bindings.md, "Discovery pass") has run twice and its findings are rows in the backlog.
fixture.py: the small fixed database shared by census.py and profile_paths.py. Same code on both wheels (`import arcadedb`).
  D    document type  id INTEGER (UNIQUE index), name STRING, val DOUBLE            n_docs rows (insert_many)
  V    vertex type    id INTEGER (UNIQUE index);  E edge type                       n_vert vertices, n_vert*deg edges (graph_batch)
  Doc  vertex type    id INTEGER, vec ARRAY_OF_FLOATS + LSM_VECTOR index (cosine, quantization NONE, as tests/test_equivalence.py)   n_vec rows (0 = no vector index)
Everything is seeded; the rid lists come back as strings."""
import os
import shutil


def sql(db, text, *args):
    r = db.command("sql", text, *args)
    if r is not None:
        try:
            r.close()
        except Exception:  # nosec B110 - a closed or non-cursor reply is fine here
            pass


def rids(db, text):
    out = [str(r["rid"]) for r in db.query("sql", text).to_list()]
    if not out or not all(x.startswith("#") for x in out):
        raise RuntimeError(f"rid query returned {out[:3]!r} for {text!r}")
    return out


class Fixture:
    pass


def build(a, path, n_docs=200, n_vert=60, deg=3, n_vec=0, dim=16, seed=11):
    import numpy as np

    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    db = a.create_database(path)
    for s in (
        "CREATE DOCUMENT TYPE D",
        "CREATE PROPERTY D.id INTEGER",
        "CREATE PROPERTY D.name STRING",
        "CREATE PROPERTY D.val DOUBLE",
        "CREATE INDEX ON D (id) UNIQUE",
        "CREATE VERTEX TYPE V",
        "CREATE PROPERTY V.id INTEGER",
        "CREATE INDEX ON V (id) UNIQUE",
        "CREATE EDGE TYPE E",
    ):
        sql(db, s)
    db.insert_many("D", [{"id": i, "name": f"n{i}", "val": i * 0.5} for i in range(n_docs)])
    with db.graph_batch() as gb:
        vr = gb.create_vertices("V", [{"id": i} for i in range(n_vert)])
        src = [vr[i % n_vert] for i in range(n_vert * deg)]
        dst = [vr[(i * 7 + 1) % n_vert] for i in range(n_vert * deg)]
        gb.new_edges(src, "E", dst)
    fx = Fixture()
    fx.db, fx.path, fx.index, fx.vecs, fx.dim = db, path, None, None, dim
    fx.n_docs, fx.n_vert = n_docs, n_vert
    if n_vec:
        sql(db, "CREATE VERTEX TYPE Doc")
        sql(db, "CREATE PROPERTY Doc.id INTEGER")
        sql(db, "CREATE PROPERTY Doc.vec ARRAY_OF_FLOATS")
        fx.vecs = np.random.default_rng(seed).standard_normal((n_vec, dim)).astype(np.float32)
        for lo in range(0, n_vec, 1000):
            with db.transaction():
                for i in range(lo, min(n_vec, lo + 1000)):
                    sql(db, "INSERT INTO Doc SET id = ?, vec = ?", i, fx.vecs[i].tolist())
        fx.index = db.create_vector_index("Doc", "vec", dimensions=dim, id_property="id", distance_function="cosine", quantization="NONE")
    fx.drids = rids(db, "SELECT @rid AS rid FROM D ORDER BY id")
    fx.vrids = rids(db, "SELECT @rid AS rid FROM V ORDER BY id")
    fx.erids = rids(db, "SELECT @rid AS rid FROM E")
    return fx

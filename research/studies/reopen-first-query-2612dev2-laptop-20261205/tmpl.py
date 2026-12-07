#!/usr/bin/env python3
"""tmpl.py SHAPE DBDIR ROOT: build ONE template database (untimed, once, on the pinned native wheel, CELL_TREE), close it, print
"TEMPLATE ok SHAPE". d1: 100k documents D(k UNIQUE, v = 7k, s); d2: 1M documents with the same plus g = k % 1000 and a non-unique index
on g; d3: 100k vertices V(id UNIQUE) and 500k edges E (graph_batch); d4: Chunk(id, embedding 768-d) loaded with insert_many, THEN the
LSM_VECTOR index with the SQL defaults (the engine builds the graph at once), plus a 100k-row type D; d4 also writes ROOT/d4.queries.json:
101 probe ids and their stored vectors. The same steps as tpl_build.py of the study of 2026-10-26."""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.environ["CELL_TREE"])
import arcadedb as a  # noqa: E402
import gen as S  # noqa: E402

SHAPE, OUT, ROOT = sys.argv[1], sys.argv[2], sys.argv[3]
SLICE = 100_000
t0 = time.time()
ok = a.__backend__ == "native"
db = a.create_database(OUT)


def cmd(sql):
    r = db.command("sql", sql)
    if r is not None:
        r.close()


def count(sql):
    return int(db.query("sql", sql).to_list()[0]["c"])


def load_docs(n, with_g):
    steps = ["CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.k INTEGER", "CREATE PROPERTY D.v INTEGER", "CREATE PROPERTY D.s STRING"]
    steps += ["CREATE PROPERTY D.g INTEGER"] if with_g else []
    steps += ["CREATE INDEX ON D (k) UNIQUE"] + (["CREATE INDEX ON D (g) NOTUNIQUE"] if with_g else [])
    for s in steps:
        cmd(s)
    for lo in range(0, n, SLICE):
        db.insert_many("D", [dict(k=i, v=i * 7, s="row-%d" % i, **({"g": i % S.G_MOD} if with_g else {})) for i in range(lo, min(n, lo + SLICE))])
    return count("SELECT count(*) AS c FROM D") == n


info = ""
if SHAPE == "d1":
    ok = ok and load_docs(S.D1_N, False)
    info = f"n={S.D1_N}"
elif SHAPE == "d2":
    ok = ok and load_docs(S.D2_N, True)
    info = f"n={S.D2_N}"
elif SHAPE == "d3":
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
        cmd(s)
    nv, ne = S.D3_NV, S.D3_NE
    with db.graph_batch(expected_edge_count=ne, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k} for k in range(nv)])
        for j in range(S.D3_DEG):
            for lo in range(0, nv, SLICE):
                idx = range(lo, min(nv, lo + SLICE))
                gb.new_edges([rids[i] for i in idx], "E", [rids[S.tgt(i, j, nv)] for i in idx])
        del rids
    ok = ok and count("SELECT count(*) AS c FROM V") == nv and count("SELECT count(*) AS c FROM E") == ne
    info = f"nv={nv} ne={ne}"
elif SHAPE == "d4":
    n = S.D4_N
    for s in ("CREATE VERTEX TYPE Chunk", "CREATE PROPERTY Chunk.id INTEGER", "CREATE PROPERTY Chunk.embedding ARRAY_OF_FLOATS"):
        cmd(s)
    ok = ok and load_docs(S.D4_DOCS, False)
    rows = []
    chunks = (n + 999) // 1000
    for c in range(chunks):
        m = S.vec_chunk(c)
        rows += [{"id": c * 1000 + r, "embedding": m[r]} for r in range(min(1000, n - c * 1000))]
        if len(rows) >= 10_000 or c == chunks - 1:
            db.insert_many("Chunk", rows)
            rows = []
    cmd('CREATE INDEX ON Chunk (embedding) LSM_VECTOR METADATA {"dimensions": %d, "similarity": "COSINE"}' % S.D4_DIM)
    ok = ok and count("SELECT count(*) AS c FROM Chunk") == n
    pids, cache = S.probe_ids(n), {}

    def vec(p):
        c = p // 1000
        if c not in cache:
            cache[c] = S.vec_chunk(c)
        return cache[c][p % 1000].tolist()

    with open(os.path.join(ROOT, "d4.queries.json"), "w") as f:
        json.dump({"probes": pids, "vecs": [vec(p) for p in pids]}, f)
    info = f"n={n} dim={S.D4_DIM} docs={S.D4_DOCS}"
else:
    ok = False
db.close()
print(f"built {SHAPE} {info} backend={a.__backend__} seconds={time.time() - t0:.1f}", flush=True)
print(f"TEMPLATE ok {SHAPE}" if ok else f"TEMPLATE failed {SHAPE}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)

#!/usr/bin/env python3
"""REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. tpl_build.py SHAPE DBDIR QFILE: build ONE template database (untimed, a one-off; tpl.sh calls it) with the native wheel on PYTHONPATH (env BUILDER=jvm for the JVM wheel), close it, print `BUILD ok SHAPE ...`.
  d1  100k documents D(k INTEGER UNIQUE, v = 7k, s = 'row-k');   d2  1M documents with the same plus g = k % 1000 and a NOTUNIQUE index on g;   d3  100k vertices V(id UNIQUE) + 500k edges E (graph_batch; vertex i -> tgt(i, j), j = 0..4);
  d4  Chunk(id, embedding ARRAY_OF_FLOATS 768-d unit vectors) loaded with insert_many, THEN `CREATE INDEX ON Chunk (embedding) LSM_VECTOR METADATA {"dimensions": 768, "similarity": "COSINE"}` (everything else the SQL defaults; the engine builds the graph at once),
      plus the 100k-row type D(k UNIQUE, v, s). d4 also writes QFILE: 101 probe ids and their stored vectors (the query vectors of every run). Indexes are created before the load for D (as the OLTP units of the which-package study do)."""
import json, os, sys, time
import shapes as S
SHAPE, OUT, QFILE = sys.argv[1], sys.argv[2], sys.argv[3]
T = time.perf_counter; t_top = T()
import arcadedb as a
ok = a.__backend__ == os.environ.get("BUILDER", "native")
db = a.create_database(OUT)
SLICE = 100_000
def cmd(sql, *args):
    r = db.command("sql", sql, *args)
    if r is not None:
        try: r.close()
        except Exception: pass
def count(sql): return int(db.query("sql", sql).to_list()[0]["c"])
def load_docs(n, with_g):
    for s in ["CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.k INTEGER", "CREATE PROPERTY D.v INTEGER", "CREATE PROPERTY D.s STRING"] + (["CREATE PROPERTY D.g INTEGER"] if with_g else []) + \
             ["CREATE INDEX ON D (k) UNIQUE"] + (["CREATE INDEX ON D (g) NOTUNIQUE"] if with_g else []): cmd(s)
    for lo in range(0, n, SLICE):
        db.insert_many("D", [dict(k=i, v=i * 7, s="row-%d" % i, **({"g": i % S.G_MOD} if with_g else {})) for i in range(lo, min(n, lo + SLICE))])
    return count("SELECT count(*) AS c FROM D") == n
info = ""
if SHAPE == "d1": ok = ok and load_docs(S.D1_N, False); info = f"n={S.D1_N}"
elif SHAPE == "d2": ok = ok and load_docs(S.D2_N, True); info = f"n={S.D2_N}"
elif SHAPE == "d3":
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): cmd(s)
    NV, NE = S.D3_NV, S.D3_NE
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
        for j in range(S.D3_DEG):
            for lo in range(0, NV, SLICE):
                idx = range(lo, min(NV, lo + SLICE)); gb.new_edges([rids[i] for i in idx], "E", [rids[S.tgt(i, j, NV)] for i in idx])
        del rids
    ok = ok and count("SELECT count(*) AS c FROM V") == NV and count("SELECT count(*) AS c FROM E") == NE; info = f"nv={NV} ne={NE}"
elif SHAPE == "d4":
    N = S.D4_N
    for s in ("CREATE VERTEX TYPE Chunk", "CREATE PROPERTY Chunk.id INTEGER", "CREATE PROPERTY Chunk.embedding ARRAY_OF_FLOATS"): cmd(s)
    ok = ok and load_docs(S.D4_DOCS, False)
    rows = []
    for c in range((N + 999) // 1000):
        m = S.vec_chunk(c); rows += [{"id": c * 1000 + r, "embedding": m[r]} for r in range(min(1000, N - c * 1000))]
        if len(rows) >= 10_000 or c == (N + 999) // 1000 - 1: db.insert_many("Chunk", rows); rows = []
    cmd('CREATE INDEX ON Chunk (embedding) LSM_VECTOR METADATA {"dimensions": %d, "similarity": "COSINE"}' % S.D4_DIM)
    ok = ok and count("SELECT count(*) AS c FROM Chunk") == N
    pids = S.probe_ids(N); cache = {}
    def vec(p):
        c = p // 1000
        if c not in cache: cache[c] = S.vec_chunk(c)
        return cache[c][p % 1000].tolist()
    json.dump({"probes": pids, "vecs": [vec(p) for p in pids]}, open(QFILE, "w")); info = f"n={N} dim={S.D4_DIM} docs={S.D4_DOCS}"
else: ok = False
db.close()
print(f"INFO build {SHAPE} {info} backend={a.__backend__} seconds={T() - t_top:.1f}", flush=True)
if ok: print(f"BUILD ok {SHAPE}", flush=True)

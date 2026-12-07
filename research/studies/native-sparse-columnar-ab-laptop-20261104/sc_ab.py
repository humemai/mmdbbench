#!/usr/bin/env python3
"""REMOVE WHEN: the native-sparse-columnar-ab-laptop-20261104 study is finished. sc_ab.py ARM: ONE fresh process, three insert_many loads on the NATIVE wheel (import arcadedb, ARCADEDB_BACKEND=native). ARM A|B|Z only names the work dir and the expected wheel tree (the arm is the unzipped wheel on PYTHONPATH, run_one.sh).
Loads (the sparse lanes' call shapes, probe_sparse.py of ../paper-ingest-probes-20261104; the row generator is the probe's, same seed): sparse30 = Doc(id LONG, tokens ARRAY_OF_INTEGERS, weights ARRAY_OF_FLOATS) with an LSM_SPARSE_VECTOR index on (tokens, weights) created BEFORE the load, 30 nonzeros per row, insert_many(commit_every=500);
ragged = the same with 5 to 60 nonzeros per row (the probe's sparse_ragged); plain = Point(host STRING, ts LONG, uu/us/ui DOUBLE) with a UNIQUE index on (host, ts), insert_many(commit_every=10000): a plain-column load that crosses the columnar entry on BOTH wheels (control). Each load into its own database. The rows are built BEFORE the timer;
the timer covers the one insert_many call (figures sparse30_load_s, ragged_load_s: gating; plain_load_s: control). RESULT peak_rss_mib (VmHWM reset before the first load) and rss_pre_mib are reported, not gating.
`CHECK ok sparsecol` only when: arcadedb is under the arm's tree, _build_info SOURCE_COMMIT and the sha256 of libarcadedb.so are the arm's pinned ones (EXPECT_COMMIT, EXPECT_SO_SHA), each load crossed the arm's entries (counted at lib.call: arm B sends the sparse loads through arcadedb_n_insert_colp once per commit chunk and never through arcadedb_n_insert_rows or arcadedb_n_exec_many;
arms A and Z send them through arcadedb_n_insert_rows once per chunk and never through arcadedb_n_insert_colp; plain: arcadedb_n_insert_colp only on all arms), insert_many returned the row count, the count is right, a sample of ids (every 97th and the last) reads back with equal tokens and bit-equal float32 weights, and the sparse index answers a neighbour query for sampled rows."""
import hashlib, os, random, shutil, sys, time
import json
import numpy as np
import arcadedb as a
from arcadedb._native import lib
ARM = sys.argv[1]; pc = time.perf_counter
N = int(os.environ.get("DOCS_N", 100_000))
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
want_dir = "x/armB/" if ARM == "B" else "x/armA/"; want_commit = os.environ["EXPECT_COMMIT"]; want_so = os.environ["EXPECT_SO_SHA"]
ok = True
def info(msg): print(f"\nINFO {msg}", flush=True)
def fail(why):
    global ok
    ok = False; info(f"FAILED {ARM}: {why}")
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
ENTRIES = ("arcadedb_n_insert_colp", "arcadedb_n_insert_rows", "arcadedb_n_exec_many")
counts = {}; _o = lib.call
def _c(name, *args):
    if name in ENTRIES: counts[name] = counts.get(name, 0) + 1
    return _o(name, *args)
lib.call = _c
def used(): return {"insert_colp": counts.get(ENTRIES[0], 0), "insert_rows": counts.get(ENTRIES[1], 0), "exec_many": counts.get(ENTRIES[2], 0)}
tree = os.path.dirname(os.path.dirname(a.__file__)); so = os.path.join(os.path.dirname(a.__file__), "_native", "libarcadedb.so")
got_so = hashlib.sha256(open(so, "rb").read()).hexdigest()
import arcadedb._build_info as bi
info(f"arm={ARM} tree={tree}/ commit {bi.SOURCE_COMMIT} libarcadedb.so {so} sha256 {got_so} COLP_LISTS {lib.COLP_LISTS if hasattr(lib, 'COLP_LISTS') else 'absent'}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if bi.SOURCE_COMMIT != want_commit: fail(f"SOURCE_COMMIT {bi.SOURCE_COMMIT} is not the pinned {want_commit}")
if got_so != want_so: fail(f"libarcadedb.so sha256 {got_so} is not the pinned {want_so}")
DIMENSIONS, HEAD_DIMS, NNZ = 30_000, 1_000, 30
def sparse_vec(rng, nnz):  # probe_sparse.sparse_vec = sparse_common._sparse_vec of the harness (same draw order)
    picked, idx = set(), []
    while len(idx) < nnz:
        dim = rng.randrange(HEAD_DIMS) if len(idx) < nnz // 2 else rng.randrange(DIMENSIONS)
        if dim not in picked:
            picked.add(dim); idx.append(dim)
    return idx, [0.1 + rng.random() for _ in idx]
def sparse_rows(ragged, seed=20260707):
    rng = random.Random(seed); out = []
    for i in range(N):
        idx, vals = sparse_vec(rng, rng.randint(5, 60) if ragged else NNZ)
        out.append({"id": i, "tokens": idx, "weights": vals})
    return out
def point_rows(seed=20260707):
    rng = random.Random(seed)
    return [{"host": f"host_{i % 100}", "ts": 1_451_606_400 + (i // 100) * 10, "uu": float(rng.randrange(101)), "us": float(rng.randrange(101)), "ui": float(rng.randrange(101))} for i in range(N)]
# name: (rows builder, commit_every, entries wanted on arm B, entries wanted on arms A and Z)
chunks = lambda every: -(-N // every)
SHAPES = {
    "sparse30": (lambda: sparse_rows(False), 500, {"insert_colp": chunks(500), "insert_rows": 0, "exec_many": 0}, {"insert_colp": 0, "insert_rows": chunks(500), "exec_many": 0}),
    "ragged": (lambda: sparse_rows(True), 500, {"insert_colp": chunks(500), "insert_rows": 0, "exec_many": 0}, {"insert_colp": 0, "insert_rows": chunks(500), "exec_many": 0}),
    "plain": (point_rows, 10_000, {"insert_colp": chunks(10_000), "insert_rows": 0, "exec_many": 0}, {"insert_colp": chunks(10_000), "insert_rows": 0, "exec_many": 0}),
}
ok_hwm = reset_hwm(); rss_pre = vm("VmRSS")
for name, (build, every, want_b, want_a) in SHAPES.items():
    rows = build()  # outside the timer
    typ = "Point" if name == "plain" else "Doc"
    path = os.path.join(root, f"sc_{ARM}_{name}"); shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    if name == "plain":
        db.command("sql", "CREATE DOCUMENT TYPE Point").close()
        for c, t in (("host", "STRING"), ("ts", "LONG"), ("uu", "DOUBLE"), ("us", "DOUBLE"), ("ui", "DOUBLE")): db.command("sql", f"CREATE PROPERTY Point.{c} {t}").close()
        db.command("sql", "CREATE INDEX ON Point (host, ts) UNIQUE").close()
    else:
        db.command("sql", "CREATE DOCUMENT TYPE Doc").close()
        db.command("sql", "CREATE PROPERTY Doc.id LONG").close()
        db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS").close()
        db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS").close()
        db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA " + json.dumps({"dimensions": DIMENSIONS})).close()
    counts.clear(); t = pc()
    n = db.insert_many(typ, rows, commit_every=every)
    load = pc() - t; got = used(); want = want_b if ARM == "B" else want_a
    info(f"{name} entries insert_many {got} ({chunks(every)} chunks of {every}, {N} rows)")
    if got != want: fail(f"{name}: entries {got} are not the arm's {want}")
    cnt = int(db.query("sql", f"SELECT count(*) AS c FROM {typ}").to_list()[0]["c"])
    good = cnt == N and n == N
    ids = sorted(set(range(0, N, 97)) | {N - 1})
    if good and name == "plain":
        bad = 0
        for i in ids:
            r = rows[i]
            g = db.query("sql", "SELECT host, ts, uu, us, ui FROM Point WHERE host = :h AND ts = :t", {"h": r["host"], "t": r["ts"]}).to_list()
            if len(g) != 1 or any(g[0][k] != r[k] for k in ("host", "ts", "uu", "us", "ui")): bad += 1
        good = bad == 0; info(f"{name} readback sampled={len(ids)} mismatches={bad}")
    elif good:
        got_rows = {int(r["id"]): r for r in db.query("sql", "SELECT id, tokens, weights FROM Doc WHERE id IN :ids", {"ids": ids}).to_list()}
        bad = 0
        for i in ids:
            r = got_rows.get(i); w = rows[i]
            if r is None or [int(x) for x in r["tokens"]] != w["tokens"] or np.asarray(list(r["weights"]), dtype=np.float32).view(np.uint32).tolist() != np.asarray(w["weights"], dtype=np.float32).view(np.uint32).tolist(): bad += 1
        neigh = 0
        for i in ids[:3]:
            found = db.query("sql", "SELECT id FROM (SELECT expand(`vector.sparseNeighbors`('Doc[tokens,weights]', ?, ?, 5)))", np.asarray(rows[i]["tokens"], dtype=np.int32), np.asarray(rows[i]["weights"], dtype=np.float32)).to_list()
            neigh += 1 if found else 0
        good = bad == 0 and len(got_rows) == len(ids) and neigh == 3
        info(f"{name} readback sampled={len(got_rows)}/{len(ids)} mismatches={bad} neighbour_queries_answered={neigh}/3")
    if not good: fail(f"{name}: insert_many returned {n}, count {cnt} (want {N}) or a sampled row differs")
    res(f"{name}_load_s", load, "s")
    try: db.drop()
    except Exception:
        try: db.close()
        except Exception: pass
    shutil.rmtree(path, ignore_errors=True)
    del rows
res("peak_rss_mib", vm("VmHWM"), "MiB"); res("rss_pre_mib", rss_pre, "MiB")
info(f"{ARM} n={N} hwm_reset={ok_hwm}")
print("\nCHECK ok sparsecol" if ok else f"\nCHECK FAILED sparsecol {ARM}", flush=True)
sys.stdout.flush(); os._exit(0 if ok else 1)

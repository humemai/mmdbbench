#!/usr/bin/env python3
"""REMOVE WHEN: the native-gb-binary-vectors-ab-laptop-20261104 study is finished. gb_ab.py ARM: ONE fresh process, four graph_batch loads on the NATIVE wheel (import arcadedb, ARCADEDB_BACKEND=native). ARM A|B|Z only names the work dir and the expected wheel tree (the arm is the unzipped wheel on PYTHONPATH, run_one.sh).
Loads (the vector lanes' call shapes, probe_vertices.py of ../paper-ingest-probes-20261104): sift = 128-d integer-valued float32, graph_batch(batch_size=10000, commit_every=10000, use_wal=True), create_vertices of 10,000 rows per call; deep = 96-d normal float32, the same; e2 = 64-d normal float32, batch 5000, ONE call
for all rows, bidirectional=True; ctl = vertices WITHOUT a vector (id, views), batch 10000, per call 10000 (control: both wheels send it as text through arcadedb_n_gb). Each load into its own database, type with the vector ARRAY_OF_FLOATS and a UNIQUE_HASH index on the id. Timed per load: row building (dicts with the ndarray row of the matrix) + create_vertices + closing the graph_batch
(figures sift_load_s, deep_load_s, e2_load_s: gating; ctl_load_s: control). Data generation is outside the timer. RESULT peak_rss_mib (VmHWM reset before the first load) and rss_pre_mib are reported, not gating. `CHECK ok gbvectors` only when: arcadedb is under the arm's tree, _build_info SOURCE_COMMIT and the sha256 of libarcadedb.so are the
arm's pinned ones (EXPECT_COMMIT, EXPECT_SO_SHA), each load crossed the arm's entries (arm B: arcadedb_n_gb_bin once per chunk for create_vertices and arcadedb_n_gb never for it; arms A and Z: arcadedb_n_gb only, arcadedb_n_gb_bin never; ctl: arcadedb_n_gb only on all arms), the count is right and a sample of ids (every 97th and the last) reads back bit-equal to the float32 source."""
import hashlib, os, shutil, sys, time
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
counts = {}; _o = lib.call
def _c(name, *args):
    if name in ("arcadedb_n_gb", "arcadedb_n_gb_bin") and len(args) > 1: k = (name, args[1].decode() if isinstance(args[1], bytes) else str(args[1])); counts[k] = counts.get(k, 0) + 1
    return _o(name, *args)
lib.call = _c
def cv_entries(): return {"arcadedb_n_gb": counts.get(("arcadedb_n_gb", "create_vertices"), 0), "arcadedb_n_gb_bin": counts.get(("arcadedb_n_gb_bin", "create_vertices"), 0)}
tree = os.path.dirname(os.path.dirname(a.__file__)); so = os.path.join(os.path.dirname(a.__file__), "_native", "libarcadedb.so")
got_so = hashlib.sha256(open(so, "rb").read()).hexdigest()
import arcadedb._build_info as bi
info(f"arm={ARM} tree={tree}/ commit {bi.SOURCE_COMMIT} libarcadedb.so {so} sha256 {got_so} GB_BIN {lib.GB_BIN if hasattr(lib, 'GB_BIN') else 'absent'}")
if want_dir not in a.__file__: fail(f"arcadedb is {a.__file__}, not under {want_dir}")
if bi.SOURCE_COMMIT != want_commit: fail(f"SOURCE_COMMIT {bi.SOURCE_COMMIT} is not the pinned {want_commit}")
if got_so != want_so: fail(f"libarcadedb.so sha256 {got_so} is not the pinned {want_so}")
SHAPES = {  # name: (dim, batch, one_call, generator, type, id property, extra)
    "sift": (128, 10_000, False, "int", "Article", "vid", False),
    "deep": (96, 10_000, False, "normal", "Article", "vid", False),
    "e2": (64, 5_000, True, "normal", "Product", "pid", True),
    "ctl": (0, 10_000, False, "none", "Plain", "vid", False)}
def make_vecs(name, dim, gen, seed=7):
    rng = np.random.default_rng(seed)
    if gen == "int": return rng.integers(0, 256, size=(N, dim)).astype(np.float32)
    if gen == "normal": return rng.standard_normal(size=(N, dim)).astype(np.float32)
    return None
data = {n: make_vecs(n, s[0], s[3]) for n, s in SHAPES.items()}   # generation is outside every timer
ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); figs = {}
for name, (dim, batch, one_call, gen, typ, idp, extra) in SHAPES.items():
    vecs = data[name]; path = os.path.join(root, f"gb_{ARM}_{name}"); shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    db.command("sql", f"CREATE VERTEX TYPE {typ}").close()
    db.command("sql", f"CREATE PROPERTY {typ}.{idp} INTEGER").close()
    if extra: db.command("sql", f"CREATE PROPERTY {typ}.views INTEGER").close()
    if vecs is not None: db.command("sql", f"CREATE PROPERTY {typ}.embedding ARRAY_OF_FLOATS").close()
    elif not extra: db.command("sql", f"CREATE PROPERTY {typ}.views INTEGER").close()
    db.command("sql", f"CREATE INDEX ON {typ} ({idp}) UNIQUE_HASH").close()
    opts = dict(batch_size=batch, commit_every=batch, use_wal=True)
    if extra: opts.update(bidirectional=True, expected_edge_count=3 * N)
    per_call = N if one_call else batch
    def row(j):
        if vecs is None: return {idp: j, "views": 0}
        r = {idp: j, "embedding": vecs[j]}
        if extra: r = {"pid": j, "views": 0, "embedding": vecs[j]}
        return r
    counts.clear(); t = pc()
    with db.graph_batch(**opts) as gb:
        for s0 in range(0, N, per_call):
            gb.create_vertices(typ, [row(j) for j in range(s0, min(N, s0 + per_call))])
    load = pc() - t; used = cv_entries(); figs[name] = load
    chunk = batch; nchunks = -(-N // chunk) if not one_call else -(-N // chunk)
    want = {"arcadedb_n_gb": nchunks, "arcadedb_n_gb_bin": 0} if (ARM != "B" or vecs is None) else {"arcadedb_n_gb": 0, "arcadedb_n_gb_bin": nchunks}
    info(f"{name} entries create_vertices {used} (commit chunk {chunk}, {nchunks} chunks, dim {dim})")
    if used != want: fail(f"{name}: entries {used} are not the arm's {want}")
    cnt = int(db.query("sql", f"SELECT count(*) AS c FROM {typ}").to_list()[0]["c"])
    good = cnt == N
    if vecs is not None and good:
        ids = sorted(set(range(0, N, 97)) | {N - 1})
        rows = db.query("sql", f"SELECT {idp} AS k, embedding FROM {typ} WHERE {idp} IN :ids", {"ids": ids}).to_list()
        got = {int(r["k"]): np.asarray(list(r["embedding"]), dtype=np.float32) for r in rows}
        bad = [k for k in ids if k not in got or got[k].shape != vecs[k].shape or got[k].view(np.uint32).tolist() != vecs[k].view(np.uint32).tolist()]
        good = len(got) == len(ids) and not bad
        info(f"{name} readback sampled={len(got)}/{len(ids)} mismatches={len(bad)}")
    if not good: fail(f"{name}: count {cnt} (want {N}) or a sampled vector is not bit-equal")
    res(f"{name}_load_s", load, "s")
    try: db.drop()
    except Exception:
        try: db.close()
        except Exception: pass
    shutil.rmtree(path, ignore_errors=True)
res("peak_rss_mib", vm("VmHWM"), "MiB"); res("rss_pre_mib", rss_pre, "MiB")
info(f"{ARM} n={N} hwm_reset={ok_hwm}")
print("\nCHECK ok gbvectors" if ok else f"\nCHECK FAILED gbvectors {ARM}", flush=True)
sys.stdout.flush(); os._exit(0 if ok else 1)

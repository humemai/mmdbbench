#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. check.py LABEL: the UNTIMED correctness differential of prep.sh, one fresh process on the tree on PYTHONPATH (A or B). A type with 4 buckets holds 200 distinct 16-d vectors three times each
(ids 0..599, so equal scores across buckets); 40 random queries and 10 queries equal to stored vectors (score 0 three times); k = 1, 5, 10, 50 and 700 (above the index size); plus an allowed_rids filter (every other RID of a broad search). For each call find_nearest must equal the
old algorithm (a stable merge by score of the raw per-bucket lists from _find_neighbor_pairs, with the same filter set), same RIDs, same order, same scores. Prints one `DIFF {json}` line: ok, bad, compared, wraps (records wrapped for k = 10), digest of all answers."""
import hashlib, json, os, shutil, sys
import numpy as np
LABEL = sys.argv[1]
import arcadedb as a
import arcadedb.core as core
from arcadedb import to_java_float_array
path = os.path.join(os.environ["BENCH_WORK"], "check_db"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 4"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
base = np.random.default_rng(11).standard_normal((200, 16)).astype(np.float32)
with db.transaction():
    for i in range(600): db.command("sql", "INSERT INTO Doc SET id = ?, embedding = ?", i, base[i % 200].tolist())
idx = db.create_vector_index("Doc", "embedding", dimensions=16, id_property="id")
nb = len(list(idx._iter_lsm_indexes()))
rng = np.random.default_rng(5); queries = [rng.standard_normal(16).astype(np.float32) for _ in range(40)] + [base[i].copy() for i in range(0, 200, 20)]
def ref(q, k, allowed_set):
    jv = to_java_float_array(q); c = []
    for bi in idx._iter_lsm_indexes():
        for p in idx._find_neighbor_pairs(bi, java_vector=jv, k=k, allowed_rids_set=allowed_set, approximate=False, ef_search=None): c.append((float(p.getSecond()) + 0.0, str(p.getFirst())))
    c.sort(key=lambda x: x[0]); return c[:k], len(c)
bad = compared = 0; h = hashlib.sha256()
allowed = [rec.get_rid() for rec, _ in idx.find_nearest(queries[0], 300)][::2]
aset = idx._build_allowed_rids_set(allowed)
for flt in (False, True):
    for k in (1, 5, 10, 50, 700):
        for qi, q in enumerate(queries):
            got = [(float(s) + 0.0, rec.get_rid()) for rec, s in (idx.find_nearest(q, k, allowed_rids=allowed) if flt else idx.find_nearest(q, k))]
            want, _ = ref(q, k, aset if flt else None); compared += 1
            if got != want: bad += 1
            h.update((f"{flt}|{k}|{qi}|" + "|".join(f"{rid}:{s!r}" for s, rid in got) + "\n").encode())
wrapped = []; orig = core._wrap_java_record
def counting(record, database): wrapped.append(1); return orig(record, database)
core._wrap_java_record = counting
try: idx.find_nearest(queries[0], 10)
finally: core._wrap_java_record = orig
total = ref(queries[0], 10, None)[1]; w = len(wrapped); want_w = 10 if LABEL.startswith("B") else total
ok = bad == 0 and w == want_w and nb == 4
print("\nDIFF " + json.dumps({"label": LABEL, "ok": ok, "bad": bad, "compared": compared, "wraps": w, "wraps_expected": want_w, "buckets": nb, "digest": h.hexdigest()}), flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True)

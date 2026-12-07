#!/usr/bin/env python3
"""REMOVE WHEN: the index-types-read-ab-laptop study is finished. build_tpl.py WHEEL KIND OUTDIR INFOJSON: build ONE template database (untimed, once per wheel and kind) on the wheel the caller put on PYTHONPATH.
The type T (k INTEGER, s STRING, grp INTEGER, val DOUBLE, txt STRING) gets N documents (readlib.py closed form) by insert_many in slices of 100,000 (the shipped defaults), and the indexes of KINDS[KIND]
either BEFORE the first row (kinds A B C: the default pattern) or AFTER the last row (kinds E F: the engine's sorted bulk build); kind D has no index. NOTUNIQUE_HASH on grp (kinds B F) falls back to NOTUNIQUE when the engine refuses it
(recorded in INFOJSON as grp_index_used / grp_fallback_error). Prints `TPL ok <wheel> <kind>` only when the backend is the wheel, count(*) = N, records of the first, a middle and the last key equal the generator, and EXPLAIN shows an index for k (not for kind D).
The database is closed cleanly, nothing opens it again: tpl.sh hashes the directory (the template's pin) and every timed run works on a COPY."""
import os, shutil, sys, time, json
import arcadedb as a
from readlib import *
WH, KIND, OUT, INFO = sys.argv[1:5]; when, tk, ts, tg = KINDS[KIND]; pc = time.perf_counter
shutil.rmtree(OUT, ignore_errors=True); t00 = pc(); db = a.create_database(OUT)
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
cmd("CREATE DOCUMENT TYPE T")
for p, ty in (("k", "INTEGER"), ("s", "STRING"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("txt", "STRING")): cmd(f"CREATE PROPERTY T.{p} {ty}")
used = {"grp": tg}; ferr = None
def make_indexes():
    global ferr
    if tk is None: return
    cmd(f"CREATE INDEX ON T (k) {tk}"); cmd(f"CREATE INDEX ON T (s) {ts}")
    try: cmd(f"CREATE INDEX ON T (grp) {tg}")
    except Exception as e:
        if tg != "NOTUNIQUE_HASH": raise
        ferr = str(e)[:300]; used["grp"] = "NOTUNIQUE"; cmd("CREATE INDEX ON T (grp) NOTUNIQUE")
t_idx = 0.0
if when == "before": t = pc(); make_indexes(); t_idx += pc() - t
for lo in range(0, N, SLICE): db.insert_many("T", slice_rows(lo, min(N, lo + SLICE)))
if when == "after": t = pc(); make_indexes(); t_idx += pc() - t
cnt = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
def got(k):
    r = db.query("sql", "SELECT FROM T WHERE k = ?", k).to_list()
    return r[0] if r else None
recs = all(same_rec(got(k), k) for k in (0, N // 2, N - 1))
plan = str(db.query("sql", "EXPLAIN SELECT FROM T WHERE k = ?", 7).to_list()[0].get("executionPlanAsString", "")); uses = "INDEX" in plan.upper()
idxs = "unavailable"
try: idxs = [str(r) for r in db.query("sql", "SELECT FROM schema:indexes").to_list()][:12]
except Exception as e: idxs = "unavailable: " + str(e)[:100]
backend_ok = a.__backend__ == os.environ.get("WANT_BACKEND", a.__backend__)
db.close(); files = file_sizes(OUT); tot, idx, bkt = sizes_summary(files)
ok = backend_ok and cnt == N and recs and (uses == (tk is not None)) and tot > 0
json.dump({"wheel": WH, "kind": KIND, "n": N, "when": when, "types": [tk, ts, tg], "grp_index_used": used["grp"] if tk else None, "grp_fallback_error": ferr, "index_build_s": t_idx, "wall_s": pc() - t00, "db_bytes": tot,
           "idx_bytes": idx, "bucket_bytes": bkt, "files": files, "plan_k": plan[:300], "indexes": idxs, "backend": a.__backend__, "version": a.__version__}, open(INFO, "w"), indent=1)
print(f"TPL {'ok' if ok else 'FAILED'} {WH} {KIND} n={N} count={cnt} recs_ok={recs} uses_index={uses} grp_used={used['grp']} db_bytes={tot} idx_bytes={idx} wall_s={pc() - t00:.1f}", flush=True)
sys.stdout.flush(); os._exit(0 if ok else 1)

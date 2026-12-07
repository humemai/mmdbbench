#!/usr/bin/env python3
"""REMOVE WHEN: the native-point-read-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR #147 and folded into DECISIONS. point_call.py ARM: ONE fresh process, the four figures of the study on the native wheel's CALL path (import arcadedb, ARCADEDB_BACKEND=native; the tree
on PYTHONPATH is arm A's wheel tree, or A + the PR's Python files for arm B; ARM Z is A again). The workload is the `lookups` and `cypher_2hop` phases of ../bindings-profile-20261025/profile_workloads.py, at its PROF_SIZE=full sizes, on its databases:
  lookup_by_key_us        db.lookup_by_key("D", ["id"], [i]) + d.get("cat"), d.get("val"), NL/2 = 100,000 random ids (seed 5), us per lookup
  sql_by_id_first_us      db.query("sql", "SELECT FROM D WHERE id = ?", i).first() + r.get("cat"), r.get("val"), the other 100,000 ids, us per query
  range_1000_rows_us      db.query("sql", "SELECT id, grp, val, cat, txt FROM D WHERE id >= ? AND id < ?", lo, lo + 1000).to_list(), NL/100 = 2,000 queries, us per query
  cypher_2hop_count_us    db.query("opencypher", "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n", {"id": i}).to_list(), NC = 5,000 queries on the graph database, us per query
Warm-up first (20,000 lookups of each kind, 500 Cypher queries), as the profile. Env: BENCH_DB (a directory with docs/ and graph/: run_one.sh copies the pinned databases there), NL (default 200000), NC (default 5000), NR (default NL/100: dry runs shrink them).
Prints `RESULT <figure> <value> us` and `CHECK ok pointcall` only when every lookup hit, every range returned 1000 rows, every count is an int and the arm's code is the arm's (ARM B has lib.exec_query, A and Z do not)."""
import os, random, sys, time
import arcadedb as a
from arcadedb._native import lib
ARM = sys.argv[1]; pc = time.perf_counter
root = os.environ["BENCH_DB"]; NL = int(os.environ.get("NL", 200_000)); NC = int(os.environ.get("NC", 5000)); NR = int(os.environ.get("NR") or max(20, NL // 100))
N, NV = 1_000_000, 200_000
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
ok = ((ARM == "B") == hasattr(lib, "exec_query")) and a.__backend__ == "native" and os.path.realpath(a.__file__).count(f"x/arm{'B' if ARM == 'B' else 'A'}/") == 1
db = a.open_database(os.path.join(root, "docs"))
rng = random.Random(5); ids = [rng.randrange(N) for _ in range(NL)]; half = NL // 2
for i in ids[: NL // 10]:
    db.lookup_by_key("D", ["id"], [i]); db.query("sql", "SELECT FROM D WHERE id = ?", i).first()
t = pc()
for i in ids[:half]:
    d = db.lookup_by_key("D", ["id"], [i])
    if d is None: ok = False; continue
    d.get("cat"), d.get("val")
res("lookup_by_key_us", (pc() - t) / half * 1e6, "us")
t = pc()
for i in ids[half:]:
    r = db.query("sql", "SELECT FROM D WHERE id = ?", i).first()
    if r is None: ok = False; continue
    r.get("cat"), r.get("val")
res("sql_by_id_first_us", (pc() - t) / (NL - half) * 1e6, "us")
t = pc()
for j in range(NR):
    lo = rng.randrange(max(1, N - 1000))
    if len(db.query("sql", "SELECT id, grp, val, cat, txt FROM D WHERE id >= ? AND id < ?", lo, lo + 1000).to_list()) != 1000: ok = False
res("range_1000_rows_us", (pc() - t) / NR * 1e6, "us")
db.close()
db = a.open_database(os.path.join(root, "graph"))
nv_ = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]
if nv_ != NV: ok = False
rng = random.Random(6); gids = [rng.randrange(NV) for _ in range(NC)]
q = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
for i in gids[: max(1, NC // 10)]: db.query("opencypher", q, {"id": i}).to_list()
t = pc()
for i in gids:
    rows = db.query("opencypher", q, {"id": i}).to_list()
    if len(rows) != 1 or type(rows[0]["n"]) is not int: ok = False
res("cypher_2hop_count_us", (pc() - t) / NC * 1e6, "us")
db.close()
print(f"\nINFO pointcall arm={ARM} tree={os.path.dirname(os.path.realpath(a.__file__))} exec_query={hasattr(lib, 'exec_query')} NL={NL} NR={NR} NC={NC}", flush=True)
print(f"\nCHECK ok pointcall" if ok else f"\nCHECK FAILED pointcall arm={ARM}", flush=True); sys.stdout.flush(); os._exit(0 if ok else 1)

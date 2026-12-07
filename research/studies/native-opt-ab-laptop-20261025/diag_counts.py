#!/usr/bin/env python3
"""diag_counts.py N (2026-10-31): untimed diagnosis of the native-opt warm workload's CHECK FAILED at full size (counts_ok=False, warm_agg answer_ok=False
on every arm). Builds the same documents (insert_many in 100k chunks) and graph (graph_batch, parallel_flush=True) as opt_ab.py, then prints
count(*) right after the load, a count through the unique index (id >= 0), the per-group counts against the expected ones, the edge count, and the
same counts again after a pause: a count that is right after the pause means records that were not yet visible, one that stays wrong means records lost."""
import os, random, sys, time

import numpy as np
import arcadedb

N = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
NV, NE = 100_000, 500_000
db = arcadedb.create_database(os.path.join(os.environ.get("BENCH_WORK", "/tmp"), f"diag-{N}"))
q = lambda s: db.query("sql", s).to_list()
ids = np.arange(N, dtype=np.int64); grp = ids % 1000
data = {"id": ids, "grp": grp, "cat": ["c%d" % (k % 20) for k in range(N)], "val": (ids * 37 % 10007) / 7.0}; names = list(data)
db.command("sql", "CREATE DOCUMENT TYPE T")
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("cat", "STRING"), ("val", "DOUBLE")):
    db.command("sql", f"CREATE PROPERTY T.{p} {ty}")
db.command("sql", "CREATE INDEX ON T (id) UNIQUE")
for lo in range(0, N, 100_000):
    hi = min(N, lo + 100_000); lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
    db.insert_many("T", [dict(zip(names, r)) for r in zip(*lists)])
for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
    db.command("sql", s)
rng = random.Random(2); pairs = [(rng.randrange(NV), rng.randrange(NV)) for _ in range(NE)]
with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
    rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
    for s in range(0, NE, 100_000):
        ch = pairs[s:s + 100_000]; gb.new_edges([rids[x] for x, _ in ch], "E", [rids[y] for _, y in ch])
expect = np.bincount(grp, minlength=1000)


def report(tag):
    c = q("SELECT count(*) AS c FROM T")[0]["c"]
    ci = q("SELECT count(*) AS c FROM T WHERE id >= 0")[0]["c"]
    g = {int(r["grp"]): int(r["n"]) for r in q("SELECT grp, count(*) AS n FROM T GROUP BY grp")}
    bad = [(k, g.get(k, 0), int(expect[k])) for k in range(1000) if g.get(k, 0) != expect[k]]
    ne = q("SELECT count(*) AS c FROM E")[0]["c"]; nv = q("SELECT count(*) AS c FROM V")[0]["c"]
    print(f"DIAG {tag} N={N} count_T={c} count_T_by_index={ci} groups_wrong={len(bad)} first_wrong={bad[:3]} sum_group_counts={sum(g.values())} count_V={nv} count_E={ne} want_E={NE}", flush=True)


report("now")
# the warm_agg check of opt_ab.py, field by field (2026-10-31: counts are right, so the failing part of agg_ok is in the sums or averages)
g = [(int(r["grp"]), int(r["n"]), float(r["s"]), float(r["m"])) for r in q("SELECT grp, count(*) AS n, sum(val) AS s, avg(val) AS m FROM T GROUP BY grp ORDER BY grp")]
sb = np.bincount(grp, weights=data["val"], minlength=1000); mb = sb / expect
S = np.array([x[2] for x in g]); M = np.array([x[3] for x in g])
ds, dm = np.abs(S - sb), np.abs(M - mb)
print(f"DIAG agg N={N} ids_ok={[x[0] for x in g] == list(range(1000))} counts_ok={[x[1] for x in g] == expect.tolist()} sum_allclose_1e-9={bool(np.allclose(S, sb, rtol=1e-9))} sum_max_abs={ds.max():.6g} sum_max_rel={(ds / np.abs(sb)).max():.3g} at_grp={int(ds.argmax())} engine_sum={S[ds.argmax()]!r} numpy_sum={sb[ds.argmax()]!r} avg_max_rel={(dm / np.abs(mb)).max():.3g}", flush=True)
# timed() in opt_ab.py also needs all passes EXACTLY equal (o == outs[0]): repeat the query as it does (2 warm-ups + 5 passes) and compare
runs = [[(int(r["grp"]), int(r["n"]), float(r["s"]), float(r["m"])) for r in q("SELECT grp, count(*) AS n, sum(val) AS s, avg(val) AS m FROM T GROUP BY grp ORDER BY grp")] for _ in range(7)][2:]
exact = all(o == runs[0] for o in runs); idc = all([x[:2] for x in o] == [x[:2] for x in runs[0]] for o in runs)
SS = np.array([[x[2] for x in o] for o in runs]); spread = ((SS.max(0) - SS.min(0)) / np.abs(SS.mean(0))).max()
print(f"DIAG repeat N={N} passes=5 all_exactly_equal={exact} ids_counts_equal={idc} distinct_sum_vectors={len({tuple(r) for r in SS.tolist()})} max_rel_spread_of_sums={spread:.3g}", flush=True)
time.sleep(10)
report("after10s")
db.close()
print("DIAG done", flush=True)

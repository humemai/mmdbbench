#!/usr/bin/env python3
"""Reference answers for graph_diff.py, computed by DuckDB on the identical data, and the comparison.

For one graph_diff_<variant>_<arm>.json it loads the same persons (October or
re-pin ages) and the same KNOWS edges (one direction or both) into DuckDB, then
answers the lane's Cypher by its openCypher semantics: a pattern of k
relationships matches walks whose k relationships are pairwise distinct
(relationship isomorphism), count(DISTINCT x) counts distinct end persons, and
avg() over no rows is NULL. Each per-id answer and each analytics answer is
canonicalised with the lane's own declarations (graph_common.READ_DIGEST /
OLAP_DIGEST, bench_common.result_digest) and compared with ArcadeDB's.

    taskset -c 6-7 uv run --no-project --with duckdb==1.5.4 python graph_ref.py out/graph_diff_fix_out_pin.json
"""
import csv
import datetime
import json
import os
import sys

REPO = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")
sys.path.insert(0, os.path.join(REPO, "benchmarks/experiments"))
os.environ.setdefault("BENCH_GRAPH_DATA", os.path.expanduser("~/bench-data/ldbc"))
import bench_common  # noqa: E402
import graph_common as gc  # noqa: E402
import ldbc_snb  # noqa: E402
import duckdb  # noqa: E402

PATH = sys.argv[1]
D = json.load(open(PATH))
AGES, DIRN = D["ages"], D["dir"]
cx = duckdb.connect()
cx.execute("SET threads=2; SET memory_limit='4GB'")

persons = []
if AGES == "fix":
    root = ldbc_snb._root("sf1")
    with open(root / "person_0_0.csv", newline="", encoding="utf-8") as f:
        r = csv.reader(f, delimiter="|")
        h = next(r)
        c = {n: i for i, n in enumerate(h)}
        place = c.get("place", len(h) - 1)
        for row in r:
            y = datetime.datetime.fromtimestamp(int(row[c["birthday"]]) / 1000, datetime.timezone.utc).year
            persons.append((int(row[c["id"]]), f"{row[c['firstName']]} {row[c['lastName']]}", max(0, 2026 - y), f"city_{row[place]}"))
else:
    persons = list(ldbc_snb.gen_persons("sf1"))
edges = []
for s, d, since in ldbc_snb.gen_edges("sf1"):
    edges.append((s, d))
    if DIRN == "both":
        edges.append((d, s))
cx.execute("CREATE TABLE person(id BIGINT, name VARCHAR, age INTEGER, city VARCHAR)")
cx.executemany("INSERT INTO person VALUES (?,?,?,?)", persons)
cx.execute("CREATE TABLE knows(eid BIGINT, src BIGINT, dst BIGINT)")
cx.executemany("INSERT INTO knows VALUES (?,?,?)", [(i, s, d) for i, (s, d) in enumerate(edges)])
ids = [int(x) for x in D["ids"]]
cx.execute("CREATE TABLE starts(id BIGINT)")
cx.executemany("INSERT INTO starts VALUES (?)", [(i,) for i in ids])

ref = {}
ref["point"] = {r[0]: [(r[1], r[2])] for r in cx.execute(
    "SELECT s.id, p.name, p.age FROM starts s JOIN person p ON p.id = s.id").fetchall()}
ref["hop1"] = {r[0]: [(r[1], r[2])] for r in cx.execute(
    "SELECT s.id, count(f.id), avg(f.age) FROM starts s LEFT JOIN knows k ON k.src = s.id "
    "LEFT JOIN person f ON f.id = k.dst GROUP BY s.id").fetchall()}
ref["hop2"] = {r[0]: [(r[1],)] for r in cx.execute(
    "SELECT s.id, count(DISTINCT k2.dst) FILTER (WHERE k2.eid IS NOT NULL) FROM starts s "
    "LEFT JOIN knows k1 ON k1.src = s.id LEFT JOIN knows k2 ON k2.src = k1.dst AND k2.eid <> k1.eid GROUP BY s.id").fetchall()}
cx.execute("CREATE TABLE h3 AS SELECT s.id AS sid, k3.dst AS x FROM starts s "
           "JOIN knows k1 ON k1.src = s.id JOIN knows k2 ON k2.src = k1.dst AND k2.eid <> k1.eid "
           "JOIN knows k3 ON k3.src = k2.dst AND k3.eid <> k1.eid AND k3.eid <> k2.eid")
ref["hop3"] = {i: [(0,)] for i in ids}
for r in cx.execute("SELECT sid, count(DISTINCT x) FROM h3 GROUP BY sid").fetchall():
    ref["hop3"][r[0]] = [(r[1],)]
for t in D["thresholds"]:
    m = {i: [(0,)] for i in ids}
    for r in cx.execute(f"SELECT h3.sid, count(DISTINCT h3.x) FROM h3 JOIN person p ON p.id = h3.x WHERE p.age > {t} GROUP BY h3.sid").fetchall():
        m[r[0]] = [(r[1],)]
    ref[f"hop3f_{t}"] = m

olap = {
    "top_degree": cx.execute("SELECT src AS id, count(*) AS d FROM knows JOIN person b ON b.id = knows.dst GROUP BY src ORDER BY d DESC, id ASC LIMIT 10").fetchall(),
    "same_city_edges": cx.execute("SELECT a.city AS c, count(*) AS n FROM knows k JOIN person a ON a.id = k.src JOIN person b ON b.id = k.dst "
                                  "WHERE a.city = b.city GROUP BY a.city ORDER BY n DESC, c ASC LIMIT 10").fetchall(),
    "friend_age_by_city": cx.execute("SELECT a.city AS c, avg(b.age) AS a, count(*) AS n FROM knows k JOIN person a ON a.id = k.src "
                                     "JOIN person b ON b.id = k.dst GROUP BY a.city ORDER BY n DESC, c ASC LIMIT 10").fetchall(),
    "degree_dist": cx.execute("SELECT d AS deg, count(*) AS n FROM (SELECT src, count(*) AS d FROM knows GROUP BY src) GROUP BY d ORDER BY d").fetchall(),
    "triangles": cx.execute("SELECT count(*) FROM knows k1 JOIN knows k2 ON k2.src = k1.dst JOIN knows k3 ON k3.src = k2.dst AND k3.dst = k1.src "
                            "WHERE k1.src < k2.src AND k1.src < k3.src").fetchall(),
}

READ_KW = {"point": gc.READ_DIGEST["point"], "hop1": gc.READ_DIGEST["hop1"], "hop2": gc.READ_DIGEST["hop2"],
           "hop3": dict(columns=("n",))}
report = {"file": os.path.basename(PATH), "engine": D.get("engine"), "ages": AGES, "dir": DIRN,
          "n_person": D.get("n_person"), "n_knows": D.get("n_knows"), "ref_n_knows": len(edges), "reads": {}, "olap": {}}
for tag, reads in D["reads"].items():
    rep = {}
    for q, per in reads.items():
        kw = READ_KW.get(q) or gc.READ_DIGEST["hop3f"]
        bad = []
        for pid_s, rows in per.items():
            pid = int(pid_s)
            a = bench_common.canonical_rows(rows, columns=kw["columns"], coerce=kw.get("coerce"))
            b = bench_common.canonical_rows(ref[q][pid], columns=kw["columns"], coerce=kw.get("coerce"))
            if a != b:
                bad.append((pid, a, b))
        rep[q] = {"n": len(per), "mismatch": len(bad), "examples": bad[:8]}
    report["reads"][tag] = rep
for tag, qs in D["olap"].items():
    for q, rows in qs.items():
        if isinstance(rows, dict) and "error" in rows:
            report["olap"][f"{tag}:{q}"] = rows
            continue
        da = bench_common.result_digest(rows, **gc.OLAP_DIGEST[q])
        dr = bench_common.result_digest(olap[q], **gc.OLAP_DIGEST[q])
        report["olap"][f"{tag}:{q}"] = {"agree": da["digest"] == dr["digest"], "arcade": da, "ref": dr}
# writes: what the lane's read-back should hold
base = D.get("write_base")
if base:
    ins = [(base + w, f"w{base + w}", 33, "city_0") for w in range(50)]
    upd = [(base + w, f"w{base + w}", gc.UPDATE_AGE, "city_0") for w in range(50)]
    dl = [r for r in upd if (r[0] - base) % 2 == 1]
    kw = gc.PERSON_STATE_DIGEST
    report["writes"] = {
        "insert": bench_common.result_digest(D["after_insert"], **kw)["digest"] == bench_common.result_digest(ins, **kw)["digest"],
        "update": bench_common.result_digest(D["after_update"], **kw)["digest"] == bench_common.result_digest(upd, **kw)["digest"],
        "delete_half": bench_common.result_digest(D["after_delete_half"], **kw)["digest"] == bench_common.result_digest(dl, **kw)["digest"],
        "insert_edges": len(D.get("after_insert_edges") or []),
        "edges_left_after_delete_half": D.get("after_delete_edges"),
    }
print(json.dumps({k: v for k, v in report.items() if k not in ("reads",)}, indent=1, default=str)[:5000])
for tag, rep in report["reads"].items():
    print(tag, {q: (v["n"], v["mismatch"]) for q, v in rep.items()})
    for q, v in rep.items():
        for ex in v["examples"][:3]:
            print("   ", tag, q, ex)
out = PATH.replace(".json", "_cmp.json")
json.dump(report, open(out, "w"), indent=1, default=str)
print("wrote", out)

#!/usr/bin/env python3
"""DuckDB reference for lsqb_diff.py: LSQB's nine on the identical capped SF1 slice, openCypher semantics.

The slice is built from the same ldbc_snb streams under the same caps (read from
the ArcadeDB output file and exported before ldbc_snb is imported). Edges whose
endpoint is not a loaded vertex of the declared label are dropped, which is
what the adapter's build_messages does (lookupByKey misses -> skipped).
Undirected `-[:KNOWS]-` matches each stored KNOWS edge in both orientations.
Within one MATCH, relationships are pairwise distinct; in these nine patterns
that only binds where two KNOWS edges could coincide, which the person
inequalities (or the absence of self loops) already exclude, so plain joins are
exact. OPTIONAL MATCH with no match contributes one row.

    taskset -c 6-7 uv run --no-project --with duckdb==1.5.4 python lsqb_ref.py out/lsqb_<cfg>_<arm>.json
"""
import json
import os
import sys

PATH = sys.argv[1]
D = json.load(open(PATH))
os.environ["BENCH_GRAPH_PERSON_LIMIT"] = str(D["person_limit"])
os.environ["BENCH_GRAPH_MSG_LIMIT"] = str(D["msg_limit"])
os.environ.setdefault("BENCH_GRAPH_DATA", os.path.expanduser("~/bench-data/ldbc"))
REPO = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python")
sys.path.insert(0, os.path.join(REPO, "benchmarks/experiments"))
import ldbc_snb  # noqa: E402
import duckdb  # noqa: E402

S = "sf1full"
cx = duckdb.connect()
cx.execute("SET threads=2; SET memory_limit='4GB'")
V = {"Person": set(p[0] for p in ldbc_snb.gen_persons(S))}
mc = ldbc_snb.MessageCorpus(S)
for label, gen in mc.vertex_spec():
    V[label] = set(gen)
assert not (V["Post"] & V["Comment"]), "post and comment ids collide"
cx.execute("CREATE TABLE v(label VARCHAR, id BIGINT)")
cx.executemany("INSERT INTO v VALUES (?,?)", [(l, i) for l, ids in V.items() for i in ids])
E = []
for s, d, _since in ldbc_snb.gen_edges(S):
    if s in V["Person"] and d in V["Person"]:
        E.append(("KNOWS", "Person", s, "Person", d))
for rel, sl, dl, gen in mc.edge_spec():
    for s, d in gen():
        if s in V[sl] and d in V[dl]:
            E.append((rel, sl, s, dl, d))
cx.execute("CREATE TABLE e(rel VARCHAR, sl VARCHAR, s BIGINT, dl VARCHAR, d BIGINT)")
cx.executemany("INSERT INTO e VALUES (?,?,?,?,?)", E)
for rel in ("KNOWS", "IS_LOCATED_IN", "IS_PART_OF", "HAS_MEMBER", "CONTAINER_OF", "REPLY_OF", "HAS_TAG",
            "HAS_TYPE", "HAS_CREATOR", "LIKES", "HAS_INTEREST"):
    cx.execute(f"CREATE VIEW {rel.lower()} AS SELECT * FROM e WHERE rel = '{rel}'")
cx.execute("CREATE VIEW kn AS SELECT s AS a, d AS b FROM knows UNION ALL SELECT d AS a, s AS b FROM knows")
cx.execute("CREATE VIEW msg AS SELECT id FROM v WHERE label IN ('Post','Comment')")

Q = {
    "lsqb_q1": """SELECT count(*) FROM is_part_of ip JOIN is_located_in il ON il.d = ip.s AND il.dl = 'City' AND il.sl = 'Person'
        JOIN has_member hm ON hm.d = il.s JOIN container_of co ON co.s = hm.s
        JOIN reply_of r ON r.d = co.d AND r.dl = 'Post' AND r.sl = 'Comment'
        JOIN has_tag ht ON ht.s = r.s AND ht.sl = 'Comment' JOIN has_type hy ON hy.s = ht.d""",
    "lsqb_q2": """SELECT count(*) FROM kn JOIN has_creator c1 ON c1.d = kn.a AND c1.sl = 'Comment'
        JOIN reply_of r ON r.s = c1.s AND r.dl = 'Post' JOIN has_creator c2 ON c2.s = r.d AND c2.sl = 'Post' AND c2.d = kn.b""",
    "lsqb_q3": """WITH pc AS (SELECT il.s AS p, ip.d AS country FROM is_located_in il JOIN is_part_of ip ON ip.s = il.d WHERE il.sl = 'Person')
        SELECT count(*) FROM kn k1 JOIN kn k2 ON k2.a = k1.b JOIN kn k3 ON k3.a = k2.b AND k3.b = k1.a
        JOIN pc c1 ON c1.p = k1.a JOIN pc c2 ON c2.p = k1.b AND c2.country = c1.country JOIN pc c3 ON c3.p = k2.b AND c3.country = c1.country""",
    "lsqb_q4": """WITH t AS (SELECT s AS m, count(*) AS n FROM has_tag GROUP BY s),
        c AS (SELECT s AS m, count(*) AS n FROM has_creator GROUP BY s),
        l AS (SELECT d AS m, count(*) AS n FROM likes GROUP BY d),
        r AS (SELECT d AS m, count(*) AS n FROM reply_of WHERE sl = 'Comment' GROUP BY d)
        SELECT coalesce(sum(t.n * c.n * l.n * r.n), 0) FROM msg JOIN t ON t.m = msg.id JOIN c ON c.m = msg.id JOIN l ON l.m = msg.id JOIN r ON r.m = msg.id""",
    "lsqb_q5": """SELECT count(*) FROM has_tag t1 JOIN reply_of r ON r.d = t1.s AND r.sl = 'Comment'
        JOIN has_tag t2 ON t2.s = r.s AND t2.sl = 'Comment' WHERE t1.d <> t2.d""",
    "lsqb_q6": """SELECT count(*) FROM kn k1 JOIN kn k2 ON k2.a = k1.b JOIN has_interest hi ON hi.s = k2.b WHERE k1.a <> k2.b""",
    "lsqb_q7": """WITH t AS (SELECT s AS m, count(*) AS n FROM has_tag GROUP BY s),
        c AS (SELECT s AS m, count(*) AS n FROM has_creator GROUP BY s),
        l AS (SELECT d AS m, count(*) AS n FROM likes GROUP BY d),
        r AS (SELECT d AS m, count(*) AS n FROM reply_of WHERE sl = 'Comment' GROUP BY d)
        SELECT coalesce(sum(t.n * c.n * greatest(coalesce(l.n, 0), 1) * greatest(coalesce(r.n, 0), 1)), 0)
        FROM msg JOIN t ON t.m = msg.id JOIN c ON c.m = msg.id LEFT JOIN l ON l.m = msg.id LEFT JOIN r ON r.m = msg.id""",
    "lsqb_q8": """SELECT count(*) FROM has_tag t1 JOIN reply_of r ON r.d = t1.s AND r.sl = 'Comment'
        JOIN has_tag t2 ON t2.s = r.s AND t2.sl = 'Comment'
        WHERE t1.d <> t2.d AND NOT EXISTS (SELECT 1 FROM has_tag t3 WHERE t3.s = r.s AND t3.d = t1.d)""",
    "lsqb_q9": """SELECT count(*) FROM kn k1 JOIN kn k2 ON k2.a = k1.b JOIN has_interest hi ON hi.s = k2.b
        WHERE k1.a <> k2.b AND NOT EXISTS (SELECT 1 FROM kn k3 WHERE k3.a = k1.a AND k3.b = k2.b)""",
}
ref = {q: cx.execute(sql).fetchone()[0] for q, sql in Q.items()}
counts_ref = {l: len(ids) for l, ids in V.items()}
counts_ref["Message"] = counts_ref["Post"] + counts_ref["Comment"]
for rel in ("KNOWS", "IS_LOCATED_IN", "IS_PART_OF", "HAS_MEMBER", "CONTAINER_OF", "REPLY_OF", "HAS_TAG", "HAS_TYPE",
            "HAS_CREATOR", "LIKES", "HAS_INTEREST"):
    counts_ref[rel] = cx.execute(f"SELECT count(*) FROM {rel.lower()}").fetchone()[0]
rep = {"engine": D.get("engine"), "caps": (D["person_limit"], D["msg_limit"]), "ref": ref, "cmp": {},
       "counts": {k: (D.get("counts", {}).get(k), counts_ref.get(k)) for k in counts_ref}}
for tag, qs in D["lsqb"].items():
    for q, rows in qs.items():
        a = rows[0]["n"] if isinstance(rows, list) and rows else rows
        rep["cmp"][f"{tag}:{q}"] = {"arcade": a, "ref": ref[q], "agree": a == ref[q]}
print(json.dumps(rep, indent=1, default=str))
json.dump(rep, open(PATH.replace(".json", "_cmp.json"), "w"), indent=1, default=str)

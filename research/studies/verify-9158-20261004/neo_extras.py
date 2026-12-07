#!/usr/bin/env python3
"""Run the filed queries and the Extra* queries of #8994, #8996, #8998 on Neo4j 2026.08.1, for the expected answers.

usage: neo_extras.py   (Neo4j on bolt://127.0.0.1:17689, password in ../hunt-cypher-20261003/.neo4j-pass; see neo.sh)
The setups and queries are copied from the Java files (filed repros and Extra8994/8996/8998.java); strings print as their
code points, as StringCodePoints.java and Extra8998.java print them.
"""
import os

from neo4j import GraphDatabase

HERE = os.path.dirname(os.path.abspath(__file__))
PW = open(os.path.join(HERE, "..", "hunt-cypher-20261003", ".neo4j-pass")).read().strip()
drv = GraphDatabase.driver("bolt://127.0.0.1:17689", auth=("neo4j", PW), notifications_min_severity="OFF")
G = "\U0001F600"

SPECS = {
    "ParenthesizedLiteral + Extra8994": (
        [("CREATE (a:N {id: 1}), (:N {id: 2}), (:N {id: 3}), (a)-[:R]->(:M {id: 4})", {})],
        ["WITH 1 AS x WHERE (true) RETURN x",
         "WITH 1 AS x WHERE NOT (true) RETURN x",
         "WITH 1 AS x WHERE NOT (false) RETURN x",
         "MATCH (n:N) WITH n WHERE n.id > 1 AND (true) RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WITH n WHERE n.id > 1 AND true RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE n.id > 1 AND (true) RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE (n.id = 1) OR (false) RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE (null) RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE (TRUE) RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE (False) RETURN n.id AS id ORDER BY id",
         "WITH 1 AS x WHERE ((true)) RETURN x",
         "WITH 1 AS x WHERE (true) AND (false) RETURN x",
         "WITH 1 AS x WHERE NOT (null) RETURN x",
         "MATCH (n:N) WHERE n.id = 1 OR (true) RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE (n.id > 1) RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE (n)-[:R]->() RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE NOT (n)-[:R]->() RETURN n.id AS id ORDER BY id",
         "MATCH (n:N) WHERE (n)-[:R]->() AND (true) RETURN n.id AS id ORDER BY id",
         "RETURN (true) AS x, (null) AS y"]),
    "SimpleCaseList + Extra8996": (
        [("CREATE (:N {id: 1, tags: []}), (:N {id: 2, tags: ['a']}), (:N {id: 3, tags: ['a', 'b']})", {})],
        ["MATCH (n:N) RETURN n.id AS id, CASE n.tags WHEN [] THEN 'empty' WHEN ['a'] THEN 'just a' ELSE 'other' END AS simple ORDER BY id",
         "MATCH (n:N) RETURN n.id AS id, CASE WHEN n.tags = [] THEN 'empty' WHEN n.tags = ['a'] THEN 'just a' ELSE 'other' END AS generic ORDER BY id",
         "RETURN CASE [1, 2] WHEN [1, 2] THEN 'match' ELSE 'no match' END AS r",
         "WITH [1, 2] AS w RETURN CASE [1, 2] WHEN w THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE {k: 1} WHEN {k: 1} THEN 'match' ELSE 'no match' END AS r",
         "UNWIND [1, 2, 3, 4] AS x RETURN x, CASE x WHEN 1, 2 THEN 'low' WHEN 3 THEN 'three' ELSE 'other' END AS v ORDER BY x",
         "MATCH (n:N) RETURN n.id AS id, CASE n.tags WHEN [], ['a'] THEN 'short' ELSE 'long' END AS v ORDER BY id",
         "UNWIND [1, null] AS v RETURN v, CASE v WHEN IS NULL THEN 'n' ELSE 'v' END AS r",
         "UNWIND [1, null] AS v RETURN v, CASE v WHEN IS NOT NULL THEN 'v' ELSE 'n' END AS r",
         "UNWIND [1, 7, -3] AS v RETURN v, CASE v WHEN > 5 THEN 'big' WHEN < 0 THEN 'neg' ELSE 'mid' END AS r ORDER BY v",
         "UNWIND [1, 7, -3] AS v RETURN v, CASE v WHEN > 5, < 0 THEN 'out' ELSE 'in' END AS r ORDER BY v",
         "UNWIND [1, 5, 6] AS v RETURN v, CASE v WHEN >= 5 THEN 'ge' WHEN <> 1 THEN 'ne' ELSE 'one' END AS r ORDER BY v",
         "UNWIND ['a bc', 'xbc', 'zz'] AS v RETURN v, CASE v WHEN STARTS WITH 'a b' THEN 'hit' WHEN ENDS WITH 'bc' THEN 'end' ELSE 'miss' END AS r ORDER BY v",
         "UNWIND range(1, 10) AS i RETURN CASE count(*) WHEN > 20 THEN 'big' WHEN > 5 THEN 'mid' ELSE 'small' END AS r",
         "RETURN CASE [1, 2] WHEN [1, 3] THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE [[1], {a: [2]}] WHEN [[1], {a: [2]}] THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE {a: 1, b: 2} WHEN {b: 2, a: 1} THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE [1, null] WHEN [1, null] THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE [1, 2] WHEN [1.0, 2.0] THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE 3 WHEN 1 + 2 THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE 'a b' WHEN 'a b' THEN 'match' ELSE 'no match' END AS r",
         "RETURN CASE null WHEN null THEN 'match' ELSE 'no match' END AS r"]),
    "StringCodePoints + Extra8998": (
        [("CREATE (:N {s: $s, t: $t, u: $u})", {"s": G + "a", "t": G + G + "b" + G + "c", "u": "heélo"})],
        ["MATCH (n:N) RETURN size(n.s) AS size",
         "MATCH (n:N) RETURN left(n.s, 1) AS left1",
         "MATCH (n:N) RETURN substring(n.s, 1) AS from1",
         "MATCH (n:N) RETURN right(n.s, 2) AS right2",
         "MATCH (n:N) RETURN char_length(n.s) AS a, character_length(n.s) AS b, size(n.t) AS c, char_length(n.t) AS d",
         "MATCH (n:N) RETURN substring(n.s, 0, 1) AS a, substring(n.s, 1, 1) AS b, substring(n.s, 2) AS c, substring(n.s, 0, 10) AS d",
         "MATCH (n:N) RETURN substring(n.t, 1, 3) AS a, substring(n.t, 3) AS b, left(n.t, 3) AS c, right(n.t, 3) AS d",
         "MATCH (n:N) RETURN left(n.s, 5) AS a, right(n.s, 5) AS b, left(n.s, 0) AS c, right(n.s, 1) AS d",
         "MATCH (n:N) RETURN reverse(n.s) AS a, split(n.t, 'b') AS b",
         "MATCH (n:N) RETURN size(n.u) AS a, left(n.u, 3) AS b, right(n.u, 2) AS c, substring(n.u, 1, 3) AS d",
         "RETURN size([1, 2, 3]) AS a, size('') AS b, left('', 2) AS c, substring('abc', 5) AS d"]),
}


def fmt(v):
    if isinstance(v, str):
        return "[" + "".join(f" U+{ord(c):04X}" for c in v) + " ]"
    if isinstance(v, list):
        return "[" + ", ".join(fmt(x) for x in v) + "]"
    return repr(v)


print("neo4j server:", drv.get_server_info().agent)
for name, (setup, queries) in SPECS.items():
    print(f"=== {name}")
    with drv.session() as ses:
        ses.run("MATCH (n) DETACH DELETE n").consume()
        for st, params in setup:
            ses.run(st, params).consume()
        for q in queries:
            try:
                rows = [" ".join(f"{k}={fmt(r[k])}" for k in r.keys()) for r in ses.run(q)]
                print(f"{q}  ->  {rows}")
            except Exception as e:  # noqa: BLE001
                print(f"{q}  ->  ERROR {type(e).__name__}: {str(e)[:200]}")
drv.close()

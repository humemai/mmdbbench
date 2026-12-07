#!/usr/bin/env python3
"""gen_extra.py OUT.jsonl : fixed (not random) optimizer-shortcut shapes: plain aggregates per column (min/max/count from an index), GROUP BY/DISTINCT per column,
unique-id lookups and ranges, ORDER BY + SKIP/LIMIT on the indexed id, OR-unions of two indexed columns (a row matching both must not count twice)."""
import json, sys
out = []
def add(t, a, s=None, ordered=False): out.append({"id": f"x{len(out):05d}", "tmpl": t, "q": a, "s": s or a, "ordered": ordered})
COLS = ["id", "i", "l", "d", "s", "b", "g"]
for c in COLS:
    add("x_count_plain", f"SELECT count(*) AS c0, count({c}) AS c1, count(DISTINCT {c}) AS c2 FROM T")
    add("x_minmax_plain", f"SELECT min({c}) AS c0, max({c}) AS c1 FROM T")
    add("x_minmax_plain", f"SELECT min({c}) AS c0 FROM T"); add("x_minmax_plain", f"SELECT max({c}) AS c0 FROM T")
    add("x_distinct", f"SELECT DISTINCT {c} AS c0 FROM T"); add("x_group", f"SELECT {c} AS c0, count(*) AS c1 FROM T GROUP BY {c}")
    add("x_group", f"SELECT {c} AS c0, count({c}) AS c1, min(id) AS c2, max(id) AS c3 FROM T GROUP BY {c}")
    add("x_null", f"SELECT count(*) AS c0 FROM T WHERE {c} IS NULL"); add("x_null", f"SELECT count(*) AS c0 FROM T WHERE {c} IS NOT NULL")
    add("x_null", f"SELECT min(id) AS c0, max(id) AS c1 FROM T WHERE {c} IS NULL")
    for d in ("", " DESC"):
        for lm in (1, 7, 100):
            add("x_order", f"SELECT id AS c0 FROM T ORDER BY {c}{d}, id LIMIT {lm}", ordered=True)
            add("x_order", f"SELECT id AS c0, {c} AS c1 FROM T WHERE {c} IS NOT NULL ORDER BY {c}{d}, id SKIP 5 LIMIT {lm}", f"SELECT id AS c0, {c} AS c1 FROM T WHERE {c} IS NOT NULL ORDER BY {c}{d}, id LIMIT {lm} OFFSET 5", True)
for k in (-1, 0, 1, 2, 7, 100, 1499, 2999, 3000, 99999, 29999, 30000):
    add("x_id", f"SELECT id AS c0, i AS c1 FROM T WHERE id = {k}"); add("x_id", f"SELECT count(*) AS c0 FROM T WHERE id <> {k}")
    for op in ("<", "<=", ">", ">="):
        add("x_id", f"SELECT count(*) AS c0, min(id) AS c1, max(id) AS c2 FROM T WHERE id {op} {k}")
        add("x_id", f"SELECT id AS c0 FROM T WHERE id {op} {k} ORDER BY id LIMIT 5", ordered=True); add("x_id", f"SELECT id AS c0 FROM T WHERE id {op} {k} ORDER BY id DESC LIMIT 5", ordered=True)
    add("x_id", f"SELECT count(*) AS c0 FROM T WHERE id BETWEEN {k} AND {k + 500}"); add("x_id", f"SELECT count(*) AS c0 FROM T WHERE id IN [{k}, {k + 1}, {k}, 5]", f"SELECT count(*) AS c0 FROM T WHERE id IN ({k}, {k + 1}, {k}, 5)")
OR = [("i = 1", "g = 1"), ("i = 1", "i = 1"), ("i IN [1, 2]", "i = 2"), ("i > 5", "i >= 5"), ("i = 3", "s = 'a'"), ("i = 3", "s LIKE 'a%'"), ("i = 3", "l = 0"), ("s = 'a'", "s LIKE 'a%'"),
      ("i IS NULL", "g IS NULL"), ("i IS NULL", "i = 0"), ("d = 0.5", "i = 0"), ("b = true", "g = 2"), ("b = true", "b = false"), ("id < 10", "id > 20"), ("id < 10", "i = 1"), ("l = 0", "d = 0.5"),
      ("i < 0", "g < 0"), ("s = ''", "s IS NULL"), ("s > 'a'", "s < 'B'"), ("g = 1", "g <> 1")]
for a, b in OR:
    sa, sb = a.replace("[", "(").replace("]", ")"), b.replace("[", "(").replace("]", ")")
    for sel in ("count(*)", "count(DISTINCT id)", "sum(id)", "min(i)", "max(l)"):
        add("x_or", f"SELECT {sel} AS c0 FROM T WHERE {a} OR {b}", f"SELECT {sel} AS c0 FROM T WHERE {sa} OR {sb}")
        add("x_and", f"SELECT {sel} AS c0 FROM T WHERE {a} AND {b}", f"SELECT {sel} AS c0 FROM T WHERE {sa} AND {sb}")
    add("x_or", f"SELECT id AS c0 FROM T WHERE {a} OR {b} ORDER BY id LIMIT 20", f"SELECT id AS c0 FROM T WHERE {sa} OR {sb} ORDER BY id LIMIT 20", True)
    add("x_or", f"SELECT g AS c0, count(*) AS c1 FROM T WHERE {a} OR {b} GROUP BY g", f"SELECT g AS c0, count(*) AS c1 FROM T WHERE {sa} OR {sb} GROUP BY g")
with open(sys.argv[1], "w", encoding="utf-8") as o:
    for r in out: o.write(json.dumps(r, ensure_ascii=False) + "\n")
print(len(out))

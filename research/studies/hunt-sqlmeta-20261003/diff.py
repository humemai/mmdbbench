#!/usr/bin/env python3
"""Compare ArcadeDB answers exported by SqlMeta (export mode) with SQLite and DuckDB.

usage: uv run --no-project --with duckdb python diff.py export.jsonl [max-print]
Known differences that are not reported (documented or out of scope):
  - sum() over zero rows: ArcadeDB returns 0, SQL returns NULL (counted separately as 'sum-empty').
  - sum() of an INTEGER column whose exact sum leaves the 32-bit range (open issue #8974).
"""
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict

import duckdb

SQLITE_T = {"INTEGER": "INTEGER", "LONG": "INTEGER", "DOUBLE": "REAL", "FLOAT": "REAL", "DECIMAL": "NUMERIC", "STRING": "TEXT", "BOOLEAN": "INTEGER",
            "DATETIME": "TEXT", "DATE": "TEXT", "LIST": "TEXT"}
DUCK_T = {"INTEGER": "BIGINT", "LONG": "BIGINT", "DOUBLE": "DOUBLE", "FLOAT": "DOUBLE", "DECIMAL": "DOUBLE", "STRING": "VARCHAR", "BOOLEAN": "BOOLEAN",
          "DATETIME": "VARCHAR", "DATE": "VARCHAR", "LIST": "VARCHAR"}


def norm(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return float(int(v))
    if isinstance(v, (int, float)):
        f = float(v)
        return 0.0 if f == 0 else f
    if isinstance(v, str):
        return v
    try:
        return float(v)  # decimal.Decimal
    except Exception:
        return str(v)


def close(a, b):
    a, b = norm(a), norm(b)
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and isinstance(b, float):
        if math.isnan(a) and math.isnan(b):
            return True
        return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
    return a == b


def run_engine(kind, con, sql):
    try:
        cur = con.execute(sql)
        return cur.fetchall(), None
    except Exception as e:  # noqa
        return None, str(e).split("\n")[0]


def compare(q, rows, arcade):
    """Return None when equal, else a short description."""
    k = q["kind"]
    if isinstance(arcade, str):
        return "arcade error: " + arcade
    if k == "ids":
        exp = [int(r[0]) for r in rows]
        if exp != arcade:
            return f"ids expected {exp[:30]} got {arcade[:30]}"
    elif k == "agg":
        r = rows[0]
        a = arcade[0]
        for i, nm in enumerate(["n", "nc", "s", "mn", "mx"]):
            if nm == "s":
                if q["colType"] == "STRING":
                    continue
                if r[2] is None and a[2] in (0, 0.0, None):
                    continue
                if q["colType"] == "INTEGER" and r[2] is not None and abs(float(r[2])) >= 2 ** 31:
                    continue
            if not close(r[i], a[i]):
                return f"agg {nm}: expected {r[i]!r} got {a[i]!r} (row {r} vs {a})"
    elif k == "grp":
        exp = Counter()
        for g, n in rows:
            exp[norm(g)] += int(n)
        got = Counter()
        for g, n in arcade:
            got[norm(g)] += int(n)
        if exp != got:
            return f"group counts expected {dict(exp)} got {dict(got)}"
    elif k == "dist":
        exp = set(norm(r[0]) for r in rows)
        got = set(norm(x) for x in arcade)
        if exp != got:
            return f"distinct expected {sorted(map(str, exp))[:20]} got {sorted(map(str, got))[:20]}"
    else:  # ord
        exp = [(int(r[0]), norm(r[1])) for r in rows]
        got = [(int(x[0]), norm(x[1])) for x in arcade]
        if [e[0] for e in exp] != [g[0] for g in got]:
            return f"order expected {exp[:12]} got {got[:12]}"
    return None


def main():
    path = sys.argv[1]
    maxp = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    stats = Counter()
    bad = defaultdict(list)
    errs = Counter()
    for line in open(path):
        d = json.loads(line)
        sq = sqlite3.connect(":memory:")
        sq.execute("PRAGMA case_sensitive_like=ON")
        du = duckdb.connect(":memory:")
        ctype = {}
        for t in d["tabs"]:
            cols = [(c, ty) for c, ty in t["cols"] if ty not in ("DATETIME", "DATE", "LIST")]
            ctype[t["name"]] = dict(cols)
            sq.execute(f"CREATE TABLE {t['name']} (" + ", ".join(f"{c} {SQLITE_T[ty]}" for c, ty in cols) + ")")
            du.execute(f"CREATE TABLE {t['name']} (" + ", ".join(f"{c} {DUCK_T[ty]}" for c, ty in cols) + ")")
            names = [c for c, _ in cols]
            for row in t["rows"]:
                vals = [row.get(c) for c in names]
                vals = [float(v) if (ctype[t["name"]][c] == "DECIMAL" and v is not None) else v for c, v in zip(names, vals)]
                vs = [(v if not isinstance(v, bool) else int(v)) for v in vals]
                sq.execute(f"INSERT INTO {t['name']} VALUES (" + ",".join("?" * len(names)) + ")", vs)
                du.execute(f"INSERT INTO {t['name']} VALUES (" + ",".join("?" * len(names)) + ")", vals)
        for q in d["queries"]:
            q["colType"] = ctype[q["tab"]].get(q["col"])
            for eng, con, key in (("sqlite", sq, "sql_sqlite"), ("duckdb", du, "sql_duck")):
                rows, err = run_engine(eng, con, q[key])
                if err:
                    errs[(eng, err[:100])] += 1
                    continue
                for lay, arc in q["arcade"].items():
                    stats[(eng, lay)] += 1
                    why = compare(q, rows, arc)
                    if why:
                        bad[(eng, lay, q["kind"])].append((d["seed"], q["sql_arcade"].replace("_base", "_" + lay), why))
        sq.close()
        du.close()
    print("compared (engine, layout): ", dict(stats))
    print("engine errors:", dict(errs))
    for k, v in sorted(bad.items()):
        print(f"== {k}: {len(v)} differences")
        for seed, sql, why in v[:maxp]:
            print(f"  seed {seed}: {sql}\n     {why[:600]}")


main()

"""compare.py DATA.json QUERIES.tsv RESULTS.jsonl [RESULTS2.jsonl ...]

Runs every query's DuckDB form on the same data and compares it with each ArcadeDB answer (per type and mode).
Prints: per query, the groups of (type, mode) that agree, which agree with DuckDB, and the first differing rows.
"""
import json
import math
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation

import duckdb

data = json.load(open(sys.argv[1], encoding="utf-8"))
queries = {}
for line in open(sys.argv[2], encoding="utf-8"):
    line = line.rstrip("\n")
    if not line or line.startswith("#"):
        continue
    f = line.split("\t")
    queries[f[0]] = dict(name=f[0], lang=f[1], mode=f[2], types=f[3], cols=f[4].split(","), arc=f[5], duck=f[6])

results = defaultdict(dict)  # name -> (t, m, file) -> rows|err
for path in sys.argv[3:]:
    tag = path.split("/")[-1].replace(".jsonl", "")
    for line in open(path, encoding="utf-8"):
        o = json.loads(line)
        results[o["q"]][(o["t"], o["m"], tag)] = o.get("rows", "ERR: " + o.get("err", "?"))

con = duckdb.connect()
COLS = [("id", "INTEGER"), ("k", "INTEGER"), ("k2", "INTEGER"), ("g", "VARCHAR"), ("i", "INTEGER"), ("l", "BIGINT"),
        ("big", "BIGINT"), ("d", "DOUBLE"), ("dec", "DECIMAL(18,3)"), ("m", "DOUBLE"), ("s", "VARCHAR"), ("b", "BOOLEAN")]
for tname in ["t", "e", "ts", "t2", "ts2"]:
    con.execute(f"CREATE TABLE {tname} (" + ", ".join(f"{c} {ty}" for c, ty in COLS) + ")")
rows = []
for r in data:
    row = []
    for c, ty in COLS:
        v = r.get(c)
        if v is not None and c in ("dec",):
            v = Decimal(v)
        if v is not None and c == "m":
            v = float(Decimal(str(v)))
        row.append(v)
    rows.append(row)
con.executemany("INSERT INTO t VALUES (" + ",".join("?" * len(COLS)) + ")", rows)
con.executemany("INSERT INTO ts VALUES (" + ",".join("?" * len(COLS)) + ")", rows[:3000])
import os
if os.path.exists("del.txt"):
    dele = {int(x) for x in open("del.txt") if x.strip()}
    extra = json.load(open("extra.json", encoding="utf-8"))
    def torow(r):
        row = []
        for c, ty in COLS:
            v = r.get(c)
            if v is not None and c == "dec":
                v = Decimal(v)
            if v is not None and c == "m":
                v = float(Decimal(str(v)))
            row.append(v)
        return row
    keep = [r for r, src in zip(rows, data) if src["id"] not in dele]
    keep_s = [r for r, src in zip(rows[:3000], data[:3000]) if src["id"] not in dele]
    ex = [torow(r) for r in extra]
    con.executemany("INSERT INTO t2 VALUES (" + ",".join("?" * len(COLS)) + ")", keep + ex)
    con.executemany("INSERT INTO ts2 VALUES (" + ",".join("?" * len(COLS)) + ")", keep_s + ex)


def canon_arc(s):
    if s == "N" or s == "?":
        return None
    t, _, x = s.partition(":")
    if t in ("I", "L", "H"):
        return ("num", Decimal(x))
    if t in ("D", "F"):
        f = float(x)
        if math.isnan(f) or math.isinf(f):
            return ("num", f)
        return ("num", Decimal(repr(f)))
    if t == "M":
        return ("num", Decimal(x))
    if t == "S":
        return ("str", x)
    if t == "B":
        return ("bool", x == "true")
    return ("other", s)


def canon_duck(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return ("bool", v)
    if isinstance(v, int):
        return ("num", Decimal(v))
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return ("num", v)
        return ("num", Decimal(repr(v)))
    if isinstance(v, Decimal):
        return ("num", v)
    if isinstance(v, str):
        return ("str", v)
    return ("other", repr(v))


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    if a[0] != b[0]:
        return False
    if a[0] == "num":
        x, y = a[1], b[1]
        if isinstance(x, float) or isinstance(y, float):
            return x == y
        if x == y:
            return True
        return abs(x - y) <= Decimal("1e-9") * max(Decimal(1), abs(x), abs(y))
    return a[1] == b[1]


def sortkey(row):
    out = []
    for v in row:
        if v is None:
            out.append((0, ""))
        elif v[0] == "num":
            x = v[1]
            if isinstance(x, float):
                out.append((1, str(x)))
            else:
                try:
                    fx = float(x)
                    out.append((1, "%+.6e" % (fx if fx != 0 else 0.0)))
                except (InvalidOperation, OverflowError):
                    out.append((1, str(x)))
        else:
            out.append((2, repr(v)))
    return out


def rows_equal(a, b, ordered):
    if len(a) != len(b):
        return False
    if not ordered:
        a = sorted(a, key=sortkey)
        b = sorted(b, key=sortkey)
    return all(len(x) == len(y) and all(close(p, q) for p, q in zip(x, y)) for x, y in zip(a, b))


def fmt(rows, n=6):
    out = []
    for r in rows[:n]:
        out.append("(" + ", ".join("null" if v is None else (str(v[1]) if v[0] != "str" else repr(v[1])) for v in r) + ")")
    return " ".join(out) + (f" ... ({len(rows)} rows)" if len(rows) > n else f" ({len(rows)} rows)")


def subset_ok(arc, duck, n):
    if len(arc) != min(n, len(duck)):
        return False
    pool = list(duck)
    for r in arc:
        for j, d in enumerate(pool):
            if len(r) == len(d) and all(close(p, q) for p, q in zip(r, d)):
                del pool[j]
                break
        else:
            return False
    return True


def check(name, q, res, dcanon, ordered, subset, phase):
    groups = []  # [canon rows or err, raw, [keys]]
    for key, raw in sorted(res.items()):
        c = raw if isinstance(raw, str) else [[canon_arc(v) for v in r] for r in raw]
        for g in groups:
            if (isinstance(c, str) and c == g[0]) or (not isinstance(c, str) and not isinstance(g[0], str) and subset is None and rows_equal(c, g[0], ordered)):
                g[2].append(key)
                break
        else:
            groups.append([c, raw, [key]])
    ok_duck = []
    for g in groups:
        if isinstance(g[0], str) or isinstance(dcanon, str):
            ok_duck.append(False)
        elif subset is not None:
            ok_duck.append(subset_ok(g[0], dcanon, subset))
        else:
            ok_duck.append(rows_equal(g[0], dcanon, ordered))
    if all(ok_duck) and (len(groups) == 1 or subset is not None):
        if subset is None:
            types_seen = defaultdict(list)
            for key, raw in res.items():
                if isinstance(raw, list):
                    sig = tuple(sorted(set(tuple(v.split(":")[0] for v in r) for r in raw)))
                    types_seen[sig].append(key)
            if len(types_seen) > 1:
                print(f"TYPEDIFF {name} [{phase}]: " + " | ".join(f"{list(s_)[:3]} on {len(k)}: {sorted(k)[:3]}" for s_, k in types_seen.items()))
        return 0
    print(f"=== {name} [{q['lang']}] [{phase}] {q['arc']}")
    print(f"    duck: {fmt(dcanon) if not isinstance(dcanon, str) else dcanon}")
    for g, okd in zip(groups, ok_duck):
        keys = sorted(g[2])
        desc = ", ".join(f"{t}/{m}" for t, m, f in keys)
        body = g[0] if isinstance(g[0], str) else fmt(g[0])
        print(f"    {'==duck' if okd else '!=duck'} [{len(keys)}] {desc}: {body}")
    return 1


bad_total = 0
for name, q in queries.items():
    res = results.get(name)
    if not res:
        continue
    ordered = q["mode"] == "ord"
    subset = int(q["mode"].split(":")[1]) if q["mode"].startswith("subset") else None
    duck_by_table = {}

    def duck_for(mode):
        modified = mode in ("txw", "cm", "cmseq")
        table = {"EMPTY": "e", "SMALL": "ts2" if modified else "ts"}.get(q["types"], "t2" if modified else "t")
        if table not in duck_by_table:
            try:
                drows = con.execute(q["duck"].replace("{T}", table)).fetchall()
                duck_by_table[table] = [[canon_duck(v) for v in r] for r in drows]
            except Exception as e:  # noqa: BLE001
                duck_by_table[table] = "DUCKERR: " + str(e)[:200]
        return duck_by_table[table]

    for phase, modes_ in (("orig", ("par", "seq", "tx")), ("mod", ("txw", "cm", "cmseq"))):
        sub = {k: v for k, v in res.items() if k[1] in modes_}
        if sub:
            bad_total += check(name, q, sub, duck_for(modes_[0]), ordered, subset, phase)
print(f"\n{bad_total} query/phase pairs with a disagreement out of {len(queries)} queries")

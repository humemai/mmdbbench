#!/usr/bin/env python3
"""run_oracles.py DATA.json QUERIES.jsonl PREFIX -> PREFIX.duck.jsonl PREFIX.lite.jsonl (query text field 's' = oracle SQL)
uv run --no-project --with duckdb python -I run_oracles.py ..."""
import json, sys, sqlite3, threading, decimal, duckdb

def build_duck(data):
    c = duckdb.connect()
    c.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
    c.execute("create table T(id bigint, i integer, l bigint, d double, s varchar, b boolean, g integer)")
    c.execute("create table U(id bigint, k bigint, v double, w varchar)")
    for t, cols in (("T", "id i l d s b g"), ("U", "id k v w")):
        cols = cols.split()
        if data.get(t): c.executemany(f"insert into {t} values ({','.join('?'*len(cols))})", [[r.get(k) for k in cols] for r in data.get(t, [])])
    return c
def build_lite(data):
    c = sqlite3.connect(":memory:"); c.execute("PRAGMA case_sensitive_like=ON")
    c.execute("create table T(id integer, i integer, l integer, d real, s text, b integer, g integer)")
    c.execute("create table U(id integer, k integer, v real, w text)")
    for t, cols in (("T", "id i l d s b g"), ("U", "id k v w")):
        cols = cols.split()
        if data.get(t): c.executemany(f"insert into {t} values ({','.join('?'*len(cols))})", [[r.get(k) for k in cols] for r in data.get(t, [])])
    return c
def fix(v):
    if isinstance(v, decimal.Decimal): return float(v)
    if isinstance(v, bool): return v
    if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))): return "#" + repr(v)
    return v
def run(con, sql, kind):
    t = threading.Timer(20.0, con.interrupt); t.start()
    try:
        cur = con.execute(sql); names = [d[0] for d in cur.description]; rows = cur.fetchmany(20001)
        if len(rows) > 20000: return {"ok": False, "err": "TOOBIG"}
        return {"ok": True, "rows": [{n: fix(v) for n, v in zip(names, r)} for r in rows]}
    except Exception as e: return {"ok": False, "err": f"{type(e).__name__}: {e}"[:300]}
    finally: t.cancel()
if __name__ == "__main__":
    data = json.load(open(sys.argv[1])); qs = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
    for kind, build in (("duck", build_duck), ("lite", build_lite)):
        con = build(data)
        with open(f"{sys.argv[3]}.{kind}.jsonl", "w", encoding="utf-8") as o:
            for q in qs:
                r = run(con, q["s"], kind); r["id"] = q["id"]; o.write(json.dumps(r, ensure_ascii=False) + "\n")

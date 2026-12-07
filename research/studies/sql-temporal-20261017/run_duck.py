#!/usr/bin/env python3
"""REMOVE WHEN: the sql-temporal candidates are filed or dropped.
run_duck.py DATA.json QUERIES.jsonl OUT.jsonl   (uv run --no-project --with duckdb python -I; session TimeZone UTC)"""
import json, sys, threading, decimal, duckdb, datetime
data = json.load(open(sys.argv[1]))["E"]; qs = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
c = duckdb.connect(); c.execute("SET TimeZone='UTC'"); c.execute("SET default_null_order='nulls_first_on_asc_last_on_desc'")
c.execute("create table E(id bigint, d1 date, d2 date, t0 timestamp, t1 timestamp, t2 timestamp, t3 timestamp_ns, s varchar)")
cols = "id d1 d2 t0 t1 t2 t3 s".split()
c.executemany("insert into E values (?, CAST(? AS DATE), CAST(? AS DATE), CAST(? AS TIMESTAMP), CAST(? AS TIMESTAMP), CAST(? AS TIMESTAMP), CAST(? AS TIMESTAMP_NS), ?)", [[r.get(k) for k in cols] for r in data])
def fix(v):
    if isinstance(v, decimal.Decimal): return float(v)
    if isinstance(v, (datetime.date, datetime.datetime)): return v.isoformat()
    return v
with open(sys.argv[3], "w", encoding="utf-8") as o:
    for q in qs:
        t = threading.Timer(20.0, c.interrupt); t.start()
        try:
            cur = c.execute(q["s"]); names = [d[0] for d in cur.description]; rows = cur.fetchmany(20001)
            r = {"ok": True, "rows": [{n: fix(v) for n, v in zip(names, x)} for x in rows]}
        except Exception as e: r = {"ok": False, "err": f"{type(e).__name__}: {e}"[:300]}
        finally: t.cancel()
        r["id"] = q["id"]; o.write(json.dumps(r, ensure_ascii=False) + "\n")

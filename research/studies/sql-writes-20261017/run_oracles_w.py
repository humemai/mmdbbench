#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""run_oracles_w.py CASES PREFIX -> PREFIX.duck.jsonl PREFIX.lite.jsonl.  Per case: fresh in-memory tables, ONE write statement (autocommit), read back every table.
uv run --no-project --with duckdb python -I run_oracles_w.py ..."""
import json, sys, sqlite3, duckdb
COLS = {"T": "id a b c s d".split(), "U": "id k v".split(), "V": "id k v df".split(), "W": "id nn x".split()}
DDL = {"lite": ["create table T(id integer, a integer, b integer, c integer, s text, d real)", "create table U(id integer, k integer, v integer)",
                "create table V(id integer, k integer unique, v integer, df integer default 7)", "create table W(id integer, nn integer not null, x integer)"],
       "duck": ["create table T(id bigint, a integer, b integer, c integer, s varchar, d double)", "create table U(id bigint, k integer, v integer)",
                "create table V(id bigint, k integer unique, v integer, df integer default 7)", "create table W(id bigint, nn integer not null, x integer)"]}
def conn(kind):
    if kind == "lite":
        c = sqlite3.connect(":memory:", isolation_level=None); c.execute("PRAGMA case_sensitive_like=ON")
    else: c = duckdb.connect()
    for s in DDL[kind]: c.execute(s)
    return c
def state(c):
    return {t: [list(r) for r in c.execute(f"select {', '.join(cs)} from {t}").fetchall()] for t, cs in COLS.items()}
def main():
    cases = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]
    for kind in ("lite", "duck"):
        c = conn(kind)
        with open(f"{sys.argv[2]}.{kind}.jsonl", "w", encoding="utf-8") as o:
            for cs in cases:
                for t in COLS: c.execute(f"delete from {t}")
                for t, cols in COLS.items():
                    if cs["rows"].get(t): c.executemany(f"insert into {t} values ({','.join('?' * len(cols))})", cs["rows"][t])
                pre = state(c); sql = cs.get(kind) or cs["std"]; r = {"id": cs["id"], "pre": pre}
                try:
                    cur = c.execute(sql)
                    if kind == "lite": n = cur.rowcount
                    else:
                        row = cur.fetchone(); n = row[0] if row else -1
                    r.update(ok=True, cnt=n)
                except Exception as e: r.update(ok=False, err=f"{type(e).__name__}: {e}"[:240], cnt=-1)
                r["post"] = state(c); o.write(json.dumps(r, ensure_ascii=False) + "\n")
main()

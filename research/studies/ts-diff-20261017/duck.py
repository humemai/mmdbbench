"""REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.  duck.py DATA.TSV QUERIES.JSONL OUT.JSONL : DuckDB answers (NaN rows are NULL: ArcadeDB's NaN = absent policy)"""
import sys, json, duckdb, decimal
con = duckdb.connect()
con.execute("CREATE TABLE M(tsms BIGINT, host VARCHAR, region VARCHAR, v DOUBLE, w DOUBLE, n BIGINT)")
rows = []
for line in open(sys.argv[1]):
    if line.startswith("#"): continue
    p = line.rstrip("\n").split("\t")
    fl = lambda x: None if x in ("", "NaN") else float(x)
    rows.append((int(p[1]), p[2], p[3] or None, fl(p[4]), fl(p[5]), None if p[6] == "" else int(p[6])))
con.executemany("INSERT INTO M VALUES (?,?,?,?,?,?)", rows)
def cv(x):
    if isinstance(x, decimal.Decimal): return float(x)
    if isinstance(x, list): return [cv(i) for i in x]
    if isinstance(x, float) and x != x: return "NaN"
    return x
with open(sys.argv[3], "w") as o:
    for line in open(sys.argv[2]):
        q = json.loads(line)
        try: r = [[cv(c) for c in row] for row in con.execute(q["duck"]).fetchall()]; o.write(json.dumps({"id": q["id"], "st": "ok", "rows": r}) + "\n")
        except Exception as e: o.write(json.dumps({"id": q["id"], "st": "err", "err": str(e)[:300]}) + "\n")

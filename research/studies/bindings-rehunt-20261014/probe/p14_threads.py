"""Concurrent readers (to_list / iter_dicts / first / params / lookup) while a writer inserts; every answer checked."""
import sys, threading, random, time, datetime as dt
from decimal import Decimal
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

db, path = fresh_db("p14")
db.command("sql", "CREATE DOCUMENT TYPE R")
db.command("sql", "CREATE PROPERTY R.i INTEGER"); db.command("sql", "CREATE PROPERTY R.d DECIMAL"); db.command("sql", "CREATE PROPERTY R.t DATETIME")
db.command("sql", "CREATE INDEX ON R (i) UNIQUE")
N = 3000
def expect(i): return {"i": i, "s": f"s{i}é", "d": Decimal(f"{i}.25"), "t": dt.datetime(2020, 1, 1, 0, 0, i % 60), "l": [i, str(i)], "m": {"k": i}}
with db.transaction():
    for i in range(N):
        db.command("sql", "INSERT INTO R SET i = :i, s = :s, d = :d, t = :t, l = :l, m = :m", expect(i))
errors = []; counts = {"reads": 0}; stop = False
def check(rows, lo, hi):
    for r in rows:
        i = r["i"]
        e = expect(i)
        got = {k: r.get(k) for k in e}
        if exact(got) != exact(e): errors.append(("row", i, got, e)); return
def reader(seed):
    rnd = random.Random(seed)
    try:
        while not stop:
            lo = rnd.randrange(0, N - 50); hi = lo + rnd.choice([1, 2, 10, 49])
            q = "SELECT FROM R WHERE i >= :lo AND i < :hi ORDER BY i"
            k = rnd.randrange(5)
            if k == 0: rows = db.query("sql", q, {"lo": lo, "hi": hi}).to_list()
            elif k == 1: rows = list(db.query("sql", q, {"lo": lo, "hi": hi}).iter_dicts())
            elif k == 2: rows = [r.to_dict() for r in db.query("sql", "SELECT FROM R WHERE i >= ? AND i < ? ORDER BY i", lo, hi)]
            elif k == 3:
                one = db.query("sql", "SELECT FROM R WHERE i = ?", lo).first()
                rows = [one.to_dict()] if one else []; hi = lo + 1
            else:
                rs = db.query("sql", "SELECT FROM R WHERE i = :i", {"i": lo}).to_list(); rows = rs; hi = lo + 1
            if [r["i"] for r in rows] != list(range(lo, hi)): errors.append(("ids", lo, hi, [r["i"] for r in rows][:5])); return
            check(rows, lo, hi); counts["reads"] += 1
    except Exception as e:
        errors.append(("exc", type(e).__name__, str(e)[:200]))
def writer():
    i = N
    try:
        while not stop:
            with db.transaction():
                for _ in range(20):
                    db.command("sql", "INSERT INTO R SET i = :i, s = 'w'", {"i": i}); i += 1
    except Exception as e:
        errors.append(("writer", type(e).__name__, str(e)[:200]))
ts = [threading.Thread(target=reader, args=(s,)) for s in range(4)] + [threading.Thread(target=writer)]
for t in ts: t.start()
time.sleep(25); stop = True
for t in ts: t.join()
print("reads", counts["reads"], "errors", len(errors))
for e in errors[:5]: print(" ", str(e)[:300])
db.close()

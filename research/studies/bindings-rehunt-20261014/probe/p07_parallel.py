"""insert_many / insert_columns parallel=True: success counts, failure reporting, iterator errors, mixed chunks."""
import sys, datetime as dt
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
import numpy as np

db, path = fresh_db("p07")
def fresh(t, buckets=3, unique=True):
    db.command("sql", f"DROP TYPE {t} IF EXISTS")
    db.command("sql", f"CREATE DOCUMENT TYPE {t} BUCKETS {buckets}")
    db.command("sql", f"CREATE PROPERTY {t}.i INTEGER")
    if unique: db.command("sql", f"CREATE INDEX ON {t} (i) UNIQUE")
def ids(t): return sorted(r["i"] for r in db.query("sql", f"SELECT i FROM {t}").to_list())
bad = 0
for N in [0, 1, 9999, 10000, 10001, 20000, 20001, 30001]:
    for b in (1, 3):
        fresh("P", b)
        r = db.insert_many("P", ({"i": i} for i in range(N)), parallel=True)
        s = ids("P")
        if r != N or s != list(range(N)):
            bad += 1; print("PAR-SUCCESS-MISMATCH N", N, "b", b, "ret", r, "stored", len(s))
# failure: duplicates in different chunks
for N, dups in [(20001, [(5, 0)]), (20001, [(15000, 0), (20000, 1)]), (30001, [(10000, 3), (10001, 3), (29999, 3)])]:
    fresh("P")
    rows = [{"i": i} for i in range(N)]
    for pos, to in dups: rows[pos]["i"] = to
    try:
        db.insert_many("P", rows, parallel=True); res = "no error"; msg = ""
    except Exception as e:
        res = type(e).__name__; msg = str(e)[:140]
    s = ids("P")
    expected_stored = N - len(dups)
    print("dups", dups, "->", res, "| stored", len(s), "expected", expected_stored, "|", msg[:100])
    if res == "no error" or len(s) != expected_stored: bad += 1; print("   PAR-FAIL-MISMATCH")
    if db.is_transaction_active(): bad += 1; print("   tx left open"); db.rollback()
# the fallback chunk in the middle (a date) with parallel
fresh("P")
rows = [{"i": i} for i in range(30000)]
rows[12345]["d"] = dt.date(2020, 1, 1)
r = db.insert_many("P", rows, parallel=True)
s = ids("P")
print("mixed fallback chunk parallel: ret", r, "stored", len(s), "ok" if s == list(range(30000)) else "MISMATCH")
if s != list(range(30000)): bad += 1
# duplicates inside the fallback chunk
fresh("P")
rows = [{"i": i} for i in range(30000)]
rows[12345]["d"] = dt.date(2020, 1, 1); rows[12346]["i"] = 0
try:
    db.insert_many("P", rows, parallel=True); res = "no error"
except Exception as e:
    res = type(e).__name__ + ": " + str(e)[:120]
print("dup inside fallback chunk:", res, "| stored", len(ids("P")), "| tx active", db.is_transaction_active())
# iterator raising
class Boom(Exception): pass
def gen(N, p):
    for i in range(N):
        if i == p: raise Boom()
        yield {"i": i}
for p in (5, 10000, 25000):
    fresh("P")
    try:
        db.insert_many("P", gen(30000, p), parallel=True); res = "no error"
    except Boom: res = "Boom"
    except Exception as e: res = type(e).__name__
    s = ids("P")
    print("iter raises at", p, "->", res, "stored", len(s), "(chunks read:", (p // 10000) * 10000, ") consecutive-from-0:", s == list(range(len(s))))
# insert_columns parallel
for N in [1, 10000, 100001]:
    fresh("P")
    r = db.insert_columns("P", {"i": np.arange(N)}, parallel=True)
    s = ids("P")
    if r != N or s != list(range(N)): bad += 1; print("COLS-PAR-MISMATCH", N, r, len(s))
fresh("P")
try:
    db.insert_columns("P", {"i": np.array([0, 1, 2, 0, 3])}, parallel=True); res = "no error"
except Exception as e: res = type(e).__name__ + ": " + str(e)[:120]
print("columns parallel dup:", res, "stored", ids("P"))
print("bad", bad)
db.close()

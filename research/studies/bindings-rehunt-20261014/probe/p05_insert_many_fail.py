"""insert_many: chunking x commit_every x failure position. Expected survivors of a sync load that fails at row f:
the rows of the commit batches before the failing one = (f // c) * c for c > 0, 0 for c <= 0; rows on success: all, in order."""
import sys, datetime as dt, itertools
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

db, path = fresh_db("p05")
bad = 0; n = 0
def fresh(t):
    db.command("sql", f"DROP TYPE {t} IF EXISTS")
    db.command("sql", f"CREATE DOCUMENT TYPE {t}")
    db.command("sql", f"CREATE PROPERTY {t}.i INTEGER")
    db.command("sql", f"CREATE INDEX ON {t} (i) UNIQUE")

def ids(t):
    return [r["i"] for r in db.query("sql", f"SELECT i FROM {t}").to_list()]

# success: counts and order
for N in [0, 1, 9999, 10000, 10001, 20000, 20001, 30000]:
    for c in [1, 3, 7, 9999, 10000, 10001, 15000, 0, -1]:
        if c in (1, 3, 7) and N > 10001: continue
        fresh("S")
        rows = [{"i": i} for i in range(N)]
        try:
            got = db.insert_many("S", iter(rows), commit_every=c)
        except Exception as e:
            got = repr(e)[:100]
        stored = ids("S"); n += 1
        if got != N or stored != list(range(N)):
            bad += 1; print("SUCCESS-MISMATCH N", N, "c", c, "ret", got, "stored", len(stored), "ordered", stored == sorted(stored))
        if db.is_transaction_active():
            bad += 1; print("TX LEFT OPEN N", N, "c", c); db.rollback()

# failure at f (duplicate key): sync, json chunks and mixed fallback chunks
for N, f in [(5, 3), (10000, 9999), (10001, 10000), (20001, 10000), (20001, 10001), (20001, 19999), (25000, 12345), (30000, 29999)]:
    for c in [1000, 7000, 10000, 10001, 15000, 25000, 0]:
        for mixed in (False, True):
            fresh("S")
            rows = [{"i": i} for i in range(N)]
            rows[f]["i"] = 0 if f != 0 else 1  # duplicate of row 0
            if mixed:
                rows[min(N - 1, f // 2)]["x"] = dt.date(2020, 1, 1)  # that chunk goes row by row
            try:
                db.insert_many("S", rows, commit_every=c)
                res = "no error"
            except Exception as e:
                res = type(e).__name__
            stored = len(ids("S")); n += 1
            expected = (f // c) * c if c > 0 else 0
            if res == "no error" or stored != expected:
                bad += 1; print("FAIL-MISMATCH N", N, "f", f, "c", c, "mixed", mixed, "->", res, "stored", stored, "expected", expected)
            if db.is_transaction_active():
                bad += 1; print("TX LEFT OPEN after failure N", N, "f", f, "c", c); db.rollback()

# the rows iterable raises at position p
class Boom(Exception): pass
def gen(N, p):
    for i in range(N):
        if i == p: raise Boom()
        yield {"i": i}
for N, p in [(10, 5), (10000, 9999), (20001, 10000), (20001, 15000), (25000, 24999)]:
    for c in [1000, 10000, 15000, 30000, 0]:
        fresh("S"); n += 1
        try:
            db.insert_many("S", gen(N, p), commit_every=c); res = "no error"
        except Boom: res = "Boom"
        except Exception as e: res = type(e).__name__
        stored = len(ids("S"))
        expected = (p // c) * c if c > 0 else 0
        if res != "Boom" or stored != expected:
            bad += 1; print("ITER-MISMATCH N", N, "p", p, "c", c, "->", res, "stored", stored, "expected", expected)
        if db.is_transaction_active():
            bad += 1; print("TX LEFT OPEN after iter error"); db.rollback()

# caller's own transaction: failure leaves it alone; the rows before stay visible inside it
for N, f in [(20001, 15000)]:
    fresh("S"); n += 1
    rows = [{"i": i} for i in range(N)]; rows[f]["i"] = 0
    db.begin()
    try:
        db.insert_many("S", rows)
    except Exception as e:
        pass
    active = db.is_transaction_active()
    inside = len(ids("S"))
    db.rollback()
    after = len(ids("S"))
    print("caller tx: active after failure", active, "rows visible inside", inside, "after caller rollback", after)

print("checked", n, "mismatch", bad)
db.close()

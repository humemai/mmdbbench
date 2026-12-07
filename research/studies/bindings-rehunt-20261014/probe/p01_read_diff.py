"""Read-transport differential: to_list / iter_dicts / first().to_dict() vs the per-row path,
random values, batch boundaries 0/1/999/1000/1001/2000/2001."""
import random, sys, datetime as dt
from decimal import Decimal
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

db, path = fresh_db("p01")
random.seed(1)
db.command("sql", "CREATE DOCUMENT TYPE D")
SURR = "\ud800"  # lone surrogate

def rnd_scalar():
    k = random.randrange(14)
    if k == 0: return None
    if k == 1: return random.choice([0, 1, -1, 2**31 - 1, 2**31, -2**31 - 1, 2**63 - 1, -2**63])
    if k == 2: return random.choice([0.0, -0.0, 1.5, 1e-7, 1e22, 1.7976931348623157e308, 5e-324, 0.1, float("nan"), float("inf"), float("-inf")])
    if k == 3: return random.choice(["", "a", 'q"uote\\', "\n\t\r", "\u0000", "\u0001", "\u007f", "é日本", "\U0001f600", "  ", SURR, "x" + SURR + "y", "\udc00\ud800"])
    if k == 4: return random.choice([True, False])
    if k == 5: return Decimal(random.choice(["0", "1E+3", "-0.000", "12345678901234567890.123456789", "1E-10", "0.10"]))
    if k == 6: return dt.date(*random.choice([(1, 1, 1), (1970, 1, 1), (9999, 12, 31), (2000, 2, 29)]))
    if k == 7: return dt.datetime(*random.choice([(1, 1, 1, 0, 0, 0, 1), (1969, 12, 31, 23, 59, 59, 999999), (2021, 2, 3, 4, 5, 6, 789123), (9999, 12, 31, 23, 59, 59, 999999)]))
    if k == 8: return b"\x00\xff\x01"
    return random.randrange(-1000, 1000)

def rnd_val(depth=0):
    k = random.randrange(8)
    if depth < 3 and k == 0:
        return [rnd_val(depth + 1) for _ in range(random.randrange(0, 4))]
    if depth < 3 and k == 1:
        return {random.choice(["a", "b", "\u0001", "", "k k", "é", SURR]): rnd_val(depth + 1) for _ in range(random.randrange(0, 4))}
    if depth < 3 and k == 2:
        return {rnd_scalar() if False else random.choice([1, 2]) for _ in range(2)}
    return rnd_scalar()

mismatch = 0
checked = 0
errors = {}
def one(i):
    return {random.choice(["a", "b", "c", "d", "e", "f"]): rnd_val() for _ in range(random.randrange(1, 6))}

# insert via per-value path so every Python value reaches the engine unchanged
rows = []
db.begin()
for i in range(3000):
    r = one(i); r["i"] = i
    try:
        doc = db.new_document("D")
        for k, v in r.items():
            doc.set(k, v)
        doc.save()
        rows.append(i)
    except Exception as e:
        errors[type(e).__name__ + ":" + str(e)[:80]] = errors.get(type(e).__name__ + ":" + str(e)[:80], 0) + 1
db.commit()
print("inserted", len(rows), "insert errors", errors)

for limit in [0, 1, 2, 999, 1000, 1001, 1999, 2000, 2001, len(rows)]:
    q = f"SELECT FROM D ORDER BY i LIMIT {limit}" if limit else "SELECT FROM D WHERE 1 = 0"
    def get(fn):
        try:
            return ("ok", [exact(r) for r in fn(db.query("sql", q))])
        except Exception as e:
            return ("err", type(e).__name__ + ":" + str(e)[:120])
    ref = get(old_path)
    ref2 = get(old_old_path)
    for name, fn in [("to_list", lambda rs: rs.to_list()), ("iter_dicts", lambda rs: list(rs.iter_dicts())),
                     ("iter_chunks", lambda rs: [x for c in rs.iter_chunks(size=7) for x in c]),
                     ("first_to_dict_loop", lambda rs: [r.to_dict() for r in rs])]:
        got = get(fn)
        checked += 1
        if got != ref:
            mismatch += 1
            print("MISMATCH", name, "limit", limit, ref[0], got[0])
            if ref[0] == "ok" and got[0] == "ok":
                for a, b in zip(ref[1], got[1]):
                    if a != b:
                        print("  ref:", a[:300]); print("  got:", b[:300]); break
                print("  lens", len(ref[1]), len(got[1]))
            else:
                print("  ref", ref[1] if ref[0]=="err" else "rows", "| got", got[1] if got[0]=="err" else "rows")
    if ref != ref2:
        print("NOTE per-row RowAccess path differs from no-bridge path at limit", limit, ref[0], ref2[0])
print("checked", checked, "mismatch", mismatch)
db.close()

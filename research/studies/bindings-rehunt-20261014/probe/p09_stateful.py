"""Stateful differential: random sequences of read operations on one ResultSet, new transport vs the old route
(TypedRows disabled -> RowAccess batches / per-row Result.to_dict; RowAccess disabled for first/get)."""
import sys, random, itertools
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
from arcadedb_embedded import results

db, path = fresh_db("p09")
db.command("sql", "CREATE DOCUMENT TYPE Q")
with db.transaction():
    for i in range(2100):
        db.command("sql", "INSERT INTO Q SET i = ?, s = ?", i, "v%d" % i)

def mode(old):
    if old:
        results._BRIDGE_CLASSES["TypedRows"] = None
    else:
        results._BRIDGE_CLASSES.pop("TypedRows", None)

def out(x):
    if isinstance(x, results.Result): return ("Result", exact(x.to_dict()))
    if isinstance(x, list): return [out(y) for y in x]
    if isinstance(x, dict): return exact(x)
    return x

def op_next(rs): return out(next(rs))
def op_iter(k):
    def f(rs): return out(list(itertools.islice(rs.iter_dicts(), k)))
    return f
def op_iter_full(rs): return out(list(rs.iter_dicts()))
def op_to_list(rs): return out(rs.to_list())
def op_first(rs): return out(rs.first())
def op_count(rs): return rs.count()
def op_close(rs): rs.close(); return "closed"
def op_chunks(rs): return out([len(c) for c in rs.iter_chunks(size=300)])
def op_one(rs): return out(rs.one())
def op_json(rs): return out(rs.to_json_list(batch_size=1000))
def op_df(rs): return len(rs.to_dataframe())
OPS = [("next", op_next), ("iter3", op_iter(3)), ("iter1", op_iter(1)), ("iter1000", op_iter(1000)), ("iter_full", op_iter_full),
       ("to_list", op_to_list), ("first", op_first), ("count", op_count), ("close", op_close), ("chunks", op_chunks),
       ("one", op_one), ("json", op_json)]
QUERIES = ["SELECT FROM Q WHERE i < 0", "SELECT FROM Q WHERE i < 1 ORDER BY i", "SELECT FROM Q WHERE i < 2 ORDER BY i", "SELECT FROM Q WHERE i < 3 ORDER BY i",
           "SELECT FROM Q WHERE i < 999 ORDER BY i", "SELECT FROM Q WHERE i < 1000 ORDER BY i", "SELECT FROM Q WHERE i < 1001 ORDER BY i",
           "SELECT FROM Q WHERE i < 2000 ORDER BY i", "SELECT FROM Q ORDER BY i", "SELECT i FROM Q WHERE i < 1000 ORDER BY i",
           "SELECT count(*) AS c FROM Q", "SELECT FROM Q WHERE i < 1 ORDER BY i"]

def run(seq, q, old):
    mode(old)
    rs = db.query("sql", q)
    res = []
    for name, f in seq:
        try:
            res.append((name, f(rs)))
        except StopIteration:
            res.append((name, "StopIteration"))
        except Exception as e:
            res.append((name, type(e).__name__ + ":" + str(e)[:60]))
    del rs
    mode(False)
    return res

random.seed(7)
bad = 0; total = 0
for it in range(1500):
    q = random.choice(QUERIES)
    seq = [random.choice(OPS) for _ in range(random.randrange(1, 5))]
    a, b = run(seq, q, True), run(seq, q, False)
    total += 1
    if a != b:
        bad += 1
        print("MISMATCH", q, [n for n, _ in seq])
        for x, y in zip(a, b):
            if x != y:
                print("   old:", str(x)[:200]); print("   new:", str(y)[:200]); break
        if bad > 8: break
print("sequences", total, "mismatches", bad)
db.close()

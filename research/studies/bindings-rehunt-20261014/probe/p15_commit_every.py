import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
import numpy as np
db, path = fresh_db("p15")
db.command("sql", "CREATE DOCUMENT TYPE C")
for ce in [0, -1, 1, 2**31 - 1, 2**31, 10**10, sys.maxsize, 2.5, "3", True]:
    for fn, call in [("insert_many", lambda ce: db.insert_many("C", [{"i": 1}] * 5, commit_every=ce)),
                     ("insert_columns", lambda ce: db.insert_columns("C", {"i": np.arange(5)}, commit_every=ce))]:
        try: r = call(ce); res = f"ok {r}"
        except Exception as e: res = f"{type(e).__name__}: {str(e)[:70]}"
        print(f"{fn:15s} commit_every={ce!r:22} {res}")
d = db.new_document("C");
print("lookup docstring check:", "list(doc) ->", end=" ")
db.command("sql", "CREATE PROPERTY C.k STRING"); db.command("sql", "CREATE INDEX ON C (k) UNIQUE")
with db.transaction(): db.new_document("C").set("k", "a").save()
rec = db.lookup_by_key("C", ["k"], ["a"])
try: print(list(rec))
except Exception as e: print(type(e).__name__, str(e)[:60])
db.close()

"""async query/command parameters after _positional_parameters (#172) against Database.query for the same statement."""
import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
db, path = fresh_db("p16")
ex = db.async_executor()
def via_async(q, args=None, **params):
    got, errs = [], []
    ex.query("sql", q, lambda r: got.append(exact(r.to_dict())), args=args, error_callback=lambda e: errs.append(str(e)[:80]), **params)
    ex.wait_completion()
    return ("ok", got) if not errs else ("err", errs)
def via_db(q, *args):
    try: return ("ok", [exact(r) for r in db.query("sql", q, *args).to_list()])
    except Exception as e: return ("err", str(e)[:80])
cases = [("SELECT ? AS a", [None]), ("SELECT ? AS a", [1]), ("SELECT ? AS a, ? AS b", [None, 2]), ("SELECT ? AS a, ? AS b", [1, "x"]),
         ("SELECT ? AS a", [[1, 2]]), ("SELECT ? AS a", [True]), ("SELECT :k AS a", [{"k": 5}]), ("SELECT ? AS a, ? AS b", [1.5, None]),
         ("SELECT ? AS a", [{"x": 1}]), ("SELECT ? AS a", [[None]])]
diff = 0
for q, args in cases:
    a = via_async(q, args)
    b = via_db(q, *args)
    # Database.query reads a lone list/tuple as the positional list; async binds it as one parameter
    print("same" if a == b else "DIFF", q, args, "| async", str(a)[:70], "| db", str(b)[:70])
db.close()

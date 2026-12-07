import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
db, path = fresh_db("p11")
db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE EDGE TYPE E")
def edges(): return db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
with db.graph_batch() as b:
    rids = b.create_vertices("V", 5)
print("vertices", len(rids))
def attempt(label, fn):
    before = edges()
    try:
        with db.graph_batch() as b:
            fn(b)
        res = "no error"
    except Exception as e:
        res = f"{type(e).__name__}: {str(e)[:110]}"
    print(f"{label:58s} -> {res}; edges added {edges() - before}")
attempt("3 sources, 3 destinations (control)", lambda b: b.new_edges(rids[:3], "E", rids[1:4]))
attempt("3 sources, 2 destinations, no properties", lambda b: b.new_edges(rids[:3], "E", rids[1:3]))
attempt("3 sources, 3 destinations, 3 property dicts (control)", lambda b: b.new_edges(rids[:3], "E", rids[1:4], [{"w": 1}, {"w": 2}, {"w": 3}]))
attempt("3 sources, 3 destinations, 2 property dicts", lambda b: b.new_edges(rids[:3], "E", rids[1:4], [{"w": 1}, {"w": 2}]))
attempt("3 sources, 2 destinations, 3 property dicts", lambda b: b.new_edges(rids[:3], "E", rids[1:3], [{"w": 1}, {"w": 2}, {"w": 3}]))
attempt("3 sources, 3 destinations, properties=[]", lambda b: b.new_edges(rids[:3], "E", rids[1:4], []))
import datetime as dt
attempt("3 edges, a datetime in the 3rd dict (per-edge fallback), 2 dicts", lambda b: b.new_edges(rids[:3], "E", rids[1:4], [{"w": 1}, {"w": dt.datetime(2020,1,1)}]))
db.close()

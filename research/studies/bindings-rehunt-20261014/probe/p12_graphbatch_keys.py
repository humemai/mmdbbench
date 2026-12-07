import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
db, path = fresh_db("p12")
db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE EDGE TYPE E")
def wipe(t):
    with db.transaction():
        db.command("sql", f"DELETE FROM {t}")
def props(t):
    return [sorted(k for k in r.keys() if not k.startswith("@")) for r in db.query("sql", f"SELECT FROM {t}").to_list()]
for label, rows in [("int key", [{1: "a"}]), ("bool key", [{True: "a"}]), ("None key", [{None: "a"}]), ("float key", [{1.5: "a"}])]:
    wipe("V")
    try:
        with db.graph_batch() as b:
            b.create_vertices("V", rows)
        print("create_vertices", label, "->", props("V"))
    except Exception as e:
        print("create_vertices", label, "->", type(e).__name__, str(e)[:100])
with db.graph_batch() as b:
    rids = b.create_vertices("V", 2)
for label, p in [("int key", [{1: "a"}]), ("None key", [{None: "a"}])]:
    wipe("E")
    try:
        with db.graph_batch() as b:
            b.new_edges([rids[0]], "E", [rids[1]], p)
        print("new_edges", label, "->", props("E"))
    except Exception as e:
        print("new_edges", label, "->", type(e).__name__, str(e)[:100])
    try:
        wipe("E")
        with db.graph_batch() as b:
            b.new_edge(rids[0], "E", rids[1], **{"x": 1})
    except Exception as e: print(e)
db.close()

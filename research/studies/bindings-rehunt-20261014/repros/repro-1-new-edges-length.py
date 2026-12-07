"""GraphBatch.new_edges with property dicts: a sequence shorter than the others drops edges without a word,
while the same call without properties raises. Prints the edges added by each call."""
import os
import tempfile

import arcadedb_embedded as arcade
from arcadedb_embedded.jvm import start_jvm

start_jvm(heap_size="1g")
db = arcade.create_database(os.path.join(tempfile.mkdtemp(prefix="ne-"), "db"))
db.command("sql", "CREATE VERTEX TYPE V")
db.command("sql", "CREATE EDGE TYPE E")
with db.graph_batch() as batch:
    rids = batch.create_vertices("V", 5)


def edges():
    return db.query("sql", "SELECT count(*) AS c FROM E").first().get("c")


def attempt(label, call):
    before = edges()
    try:
        with db.graph_batch() as batch:
            call(batch)
        outcome = "no error"
    except Exception as e:
        outcome = type(e).__name__
    print(f"{label:48s} {outcome:10s} edges added: {edges() - before}")


attempt("3 sources, 3 destinations", lambda b: b.new_edges(rids[:3], "E", rids[1:4]))
attempt("3 sources, 2 destinations", lambda b: b.new_edges(rids[:3], "E", rids[1:3]))
attempt("3, 3, 3 property dicts", lambda b: b.new_edges(rids[:3], "E", rids[1:4], [{"w": 1}, {"w": 2}, {"w": 3}]))
attempt("3, 3, 2 property dicts", lambda b: b.new_edges(rids[:3], "E", rids[1:4], [{"w": 1}, {"w": 2}]))
attempt("3, 2, 3 property dicts", lambda b: b.new_edges(rids[:3], "E", rids[1:3], [{"w": 1}, {"w": 2}, {"w": 3}]))
attempt("3, 3, properties=[]", lambda b: b.new_edges(rids[:3], "E", rids[1:4], []))
for label, row in [("int", {1: "a"}), ("bool", {True: "a"}), ("None", {None: "a"})]:
    try:
        with db.graph_batch() as batch:
            batch.create_vertices("V", [row])
        names = [n for n in db.query("sql", "SELECT FROM V ORDER BY @rid DESC LIMIT 1").first().property_names if not n.startswith("@")]
        print(f"create_vertices with a {label} property name stored the property {names}")
    except Exception as e:
        print(f"create_vertices with a {label} property name raised {type(e).__name__}")
db.close()

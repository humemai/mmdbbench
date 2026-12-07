"""Sanity: with a GraphBatch that leaves the caller's transaction alone (a stub in place of the
Java batch), the #9242 tripwire assertions hold, so a real fix would turn them XPASS."""
import os, sys, tempfile
sys.path.insert(0, "~/wt-graphbatch-tx/bindings/python/tests")
import arcadedb_embedded as arcadedb
from arcadedb_embedded.exceptions import ArcadeDBError
import test_graph_batch as t

class Stub:  # does nothing, commits nothing
    def createVertices(self, *a): return []
    def flush(self): pass
    def close(self): pass
    def newEdge(self, *a): pass

class Refuses(Stub):
    def createVertices(self, *a): raise RuntimeError("Cannot run inside a transaction")

d = tempfile.mkdtemp(dir=os.environ["S"])
with arcadedb.create_database(os.path.join(d, "db")) as db:
    t._vertex_edge_note_types(db)
    batch = db.graph_batch(parallel_flush=False)
    real = batch._java_graph_batch
    for name, stub in (("leaves open", Stub()), ("refuses", Refuses())):
        batch._java_graph_batch = stub
        active, notes, refusal = t._call_inside_the_callers_transaction(db, lambda: batch.create_vertices("V", 2))
        print(f"create_vertices, engine {name}: {(active, notes) == (True, [])} (refusal={type(refusal).__name__ if refusal else None})")
        for step in ("flush", "close"):
            active, notes, refusal = t._call_inside_the_callers_transaction(db, getattr(batch, step) if step == "flush" else (lambda: stub.close()))
            print(f"{step}, engine {name}: {(active, notes) == (True, [])}")
        # the retry tripwire's flow
        attempts = []
        db.begin(); t._save_note(db, "caller")
        with t._first_vertex_commit_attempt_fails(attempts):
            try: batch.create_vertices("V", 2)
            except ArcadeDBError as e: attempts.append("refused")
        if db.is_transaction_active(): db.commit()
        print(f"retry flow, engine {name}: notes={t._notes(db)} -> {t._notes(db) == ['caller']}")
        with db.transaction(): db.command("sql", "DELETE FROM Note")
    batch._java_graph_batch = real
    batch.close()

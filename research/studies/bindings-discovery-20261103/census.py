#!/usr/bin/env python3
"""REMOVE WHEN: the discovery pass D-2/D-3 (BACKLOG-bindings.md, "Discovery pass") has run twice (dev pair and release wheels) and its findings are rows in the backlog.
census.py OUT_DIR: D-2, the crossing census of ONE wheel (UNTIMED: wall_ms is for orientation, never a speed claim). `import arcadedb` on both wheels; the wheel is a.__backend__.
Every public method of Database, ResultSet, Result, Document/Vertex/Edge, VectorIndex, GraphBatch, TransactionContext (via the `with`), AsyncExecutor and Schema is called in a small
fixed scenario (fixture.py: 200 docs, 60 vertices, 180 edges, 300 vectors of dim 16), and the boundary crossings of that call alone are counted by counters.py (native: ctypes entry
points; JVM: JPype calls through sys.monitoring; limits in counters.py). Each scenario runs once as phase `first` and five times as phase `warm` (crossings reported as median, min, max;
wall as median). The work of a scenario's prep and post (opening a transaction, building the input, closing the cursor) is outside the window.
Env: CENSUS_EXPECT (native|jvm, the arm this process must be; mismatch exits 2), CENSUS_WORK (scratch root, default $TMPDIR/census), CENSUS_WARM (warm repetitions, default 5).
Output: OUT_DIR/census-<wheel>.tsv, OUT_DIR/coverage-<wheel>.tsv (public methods of the live classes that no scenario covers and that are not skipped by design), OUT_DIR/census-<wheel>.log.
Exit: 0 ok; 2 wrong arm; 3 counter blind (selfcheck) ; 4 no rows; 5 finished but at least one scenario ended in ERROR (rows say which)."""
import gc
import importlib.util
import inspect
import os
import shutil
import statistics
import sys
import tempfile
import time

import numpy as np

import arcadedb as a
import fixture
from counters import make_counter, selfcheck

KIND = a.__backend__
OUT = sys.argv[1]
WARM = int(os.environ.get("CENSUS_WARM", 5))
WORK = os.environ.get("CENSUS_WORK") or os.path.join(os.environ.get("TMPDIR", tempfile.gettempdir()), "census")
pn = time.perf_counter_ns
LOG = []


def log(msg):
    LOG.append(msg)
    print(msg, flush=True)


if os.environ.get("CENSUS_EXPECT") not in (None, "", KIND):
    log(f"CHECK FAILED census: this process is {KIND}, expected {os.environ['CENSUS_EXPECT']} ({a.__file__})")
    sys.exit(2)
os.makedirs(OUT, exist_ok=True)
shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK)


class Ctx:
    _u = 0
    _b = 1_000_000  # id blocks for bulk loads: never reused inside a run

    def block(self, n):
        b = Ctx._b
        Ctx._b += n + 10
        return b

    def uid(self):
        Ctx._u += 1
        return 100_000 + Ctx._u

    def scratch(self, tag):
        return os.path.join(WORK, f"{tag}-{self.uid()}")


ctx = Ctx()
SC = []
SKIP_BY_DESIGN = {
    "Database.get_java_database": "JVM object; native raises NotOnNativeYet (covered as expect-raise on native)",
    "Document.get_java_document": "JVM object; native raises NotOnNativeYet",
    "Database.to_java_rid": "JVM helper (a Java RID object)",
    "AsyncExecutor.kill": "terminates the executor without waiting; not safe to repeat",
    "AsyncExecutor.new_edge_by_keys": "needs a keyed vertex pair on the executor's own database; add when a path needs it",
    "AsyncExecutor.append_samples": "needs a TIMESERIES type",
    "VectorIndex.find_nearest_approximate": "covered as expect-raise (the fixture index is not PQ)",
}


def sc(label, scenario, run, prep=None, post=None, units=1, covers=(), expect=None, only=None, needs=()):
    SC.append(dict(label=label, scenario=scenario, run=run, prep=prep, post=post, units=units, covers=(label,) + tuple(covers), expect=expect, only=only, needs=needs))


# ----------------------------------------------------------------------------- helpers
def begin(c):
    c.db.begin()


def rollback(c, st, res):
    if c.db.is_transaction_active():
        c.db.rollback()


def commit(c, st, res):
    if c.db.is_transaction_active():
        c.db.commit()


def mk_rs(text, *args):
    return lambda c: c.db.query("sql", text, *args)


def mk_rec(i=7):
    return lambda c: c.db.lookup_by_rid(c.fx.drids[i])


def mk_vertex(i=3):
    return lambda c: c.db.lookup_by_rid(c.fx.vrids[i])


def rows(n, base):
    return [{"id": base + k, "name": f"c{base + k}", "val": k * 0.25} for k in range(n)]


SEL10 = "SELECT FROM D WHERE id < 10 ORDER BY id"
SEL1 = "SELECT FROM D WHERE id = 5"

# ----------------------------------------------------------------------------- module and lifecycle
sc("module.create_database", "empty database", lambda c, st: a.create_database(st), prep=lambda c: c.scratch("cdb"),
   post=lambda c, st, res: (res.close(), shutil.rmtree(st, ignore_errors=True)))
sc("module.open_database", "read-write reopen of a closed database", lambda c, st: a.open_database(st), prep=lambda c: _closed_db(c),
   post=lambda c, st, res: (res.close(), shutil.rmtree(st, ignore_errors=True)))
sc("module.open_database", "read_only=True", lambda c, st: a.open_database(st, read_only=True), prep=lambda c: _closed_db(c),
   post=lambda c, st, res: (res.close(), shutil.rmtree(st, ignore_errors=True)))
sc("module.database_exists", "existing path", lambda c, st: a.database_exists(c.fx.path))
sc("Database.close", "idle database", lambda c, st: st[0].close(), prep=lambda c: _open_db(c), post=lambda c, st, res: shutil.rmtree(st[1], ignore_errors=True))
sc("Database.drop", "idle database", lambda c, st: st[0].drop(), prep=lambda c: _open_db(c), post=lambda c, st, res: shutil.rmtree(st[1], ignore_errors=True))


def _closed_db(c):
    p = c.scratch("odb")
    d = a.create_database(p)
    d.close()
    return p


def _open_db(c):
    p = c.scratch("odb")
    return a.create_database(p), p


# ----------------------------------------------------------------------------- query and command
sc("Database.query", "sql select by id (call only)", lambda c, st: c.db.query("sql", "SELECT FROM D WHERE id = ?", 5))
sc("Database.query", "sql select by id, no params", lambda c, st: c.db.query("sql", SEL1))
sc("Database.query", "opencypher count by id", lambda c, st: c.db.query("opencypher", "MATCH (a:V {id: $id}) RETURN count(a) AS n", {"id": 3}))
sc("Database.command", "sql insert in a transaction", lambda c, st: c.db.command("sql", "INSERT INTO D SET id = ?, name = ?, val = ?", c.uid(), "x", 1.0), prep=begin, post=rollback)
sc("Database.command", "sql update by id in a transaction", lambda c, st: c.db.command("sql", "UPDATE D SET val = ? WHERE id = ?", 2.5, 9), prep=begin, post=rollback)
sc("Database.count_type", "type D", lambda c, st: c.db.count_type("D"))
for nm in ("get_name", "is_open", "is_read_only", "get_database_path", "is_transaction_active", "is_read_your_writes"):
    sc("Database." + nm, "idle", (lambda n: lambda c, st: getattr(c.db, n)())(nm))

# ----------------------------------------------------------------------------- ResultSet
sc("ResultSet.__iter__", "for r in rs, 10 rows", lambda c, st: [r for r in st], prep=mk_rs(SEL10), units=10, covers=("ResultSet.__next__",))
sc("ResultSet.first", "1 row", lambda c, st: st.first(), prep=mk_rs(SEL1))
sc("ResultSet.one", "1 row", lambda c, st: st.one(), prep=mk_rs(SEL1))
sc("ResultSet.count", "10 rows", lambda c, st: st.count(), prep=mk_rs(SEL10), units=10)
sc("ResultSet.to_list", "10 rows", lambda c, st: st.to_list(), prep=mk_rs(SEL10), units=10)
sc("ResultSet.iter_dicts", "10 rows", lambda c, st: list(st.iter_dicts()), prep=mk_rs(SEL10), units=10)
sc("ResultSet.iter_chunks", "10 rows, size 4", lambda c, st: list(st.iter_chunks(4)), prep=mk_rs(SEL10), units=10)
sc("ResultSet.to_json_list", "10 rows", lambda c, st: st.to_json_list(), prep=mk_rs(SEL10), units=10)
sc("ResultSet.iter_json_batches", "10 rows", lambda c, st: list(st.iter_json_batches()), prep=mk_rs(SEL10), units=10)
sc("ResultSet.to_columns", "10 rows", lambda c, st: st.to_columns(), prep=mk_rs(SEL10), units=10)
sc("ResultSet.to_arrow", "10 rows", lambda c, st: st.to_arrow(), prep=mk_rs(SEL10), units=10, needs=("pyarrow",))
sc("ResultSet.to_polars", "10 rows", lambda c, st: st.to_polars(), prep=mk_rs(SEL10), units=10, needs=("pyarrow", "polars"))
sc("ResultSet.to_dataframe", "10 rows", lambda c, st: st.to_dataframe(), prep=mk_rs(SEL10), units=10, needs=("pandas",))
sc("ResultSet.close", "unread cursor", lambda c, st: st.close(), prep=mk_rs(SEL10))

# ----------------------------------------------------------------------------- Result
RES = lambda c: c.db.query("sql", SEL1).first()  # noqa: E731
sc("Result.get", "one property", lambda c, st: st.get("name"), prep=RES)
sc("Result.get_raw", "one property", lambda c, st: st.get_raw("name"), prep=RES)
sc("Result.has_property", "present", lambda c, st: st.has_property("name"), prep=RES)
sc("Result.get_property_names", "3 properties", lambda c, st: st.get_property_names(), prep=RES)
sc("Result.property_names", "property", lambda c, st: st.property_names, prep=RES)
sc("Result.to_dict", "3 properties", lambda c, st: st.to_dict(), prep=RES)
sc("Result.to_json", "3 properties", lambda c, st: st.to_json(), prep=RES)
sc("Result.get_rid", "record row", lambda c, st: st.get_rid(), prep=RES)
sc("Result.get_element", "record row", lambda c, st: st.get_element(), prep=RES)
sc("Result.get_vertex", "vertex row", lambda c, st: st.get_vertex(), prep=lambda c: c.db.query("sql", "SELECT FROM V WHERE id = 5").first())
sc("Result.get_edge", "edge row", lambda c, st: st.get_edge(), prep=lambda c: c.db.query("sql", "SELECT FROM E LIMIT 1").first())

# ----------------------------------------------------------------------------- records
sc("Database.lookup_by_rid", "existing rid", lambda c, st: c.db.lookup_by_rid(c.fx.drids[7]))
sc("Database.lookup_by_key", "unique id", lambda c, st: c.db.lookup_by_key("D", ["id"], [7]))
sc("Document.get", "one property", lambda c, st: st.get("name"), prep=mk_rec())
sc("Document.get_raw", "one property", lambda c, st: st.get_raw("name"), prep=mk_rec())
sc("Document.has_property", "present", lambda c, st: st.has_property("name"), prep=mk_rec())
sc("Document.get_property_names", "3 properties", lambda c, st: st.get_property_names(), prep=mk_rec())
sc("Document.to_dict", "3 properties", lambda c, st: st.to_dict(), prep=mk_rec())
sc("Document.get_rid", "stored record", lambda c, st: st.get_rid(), prep=mk_rec())
sc("Document.get_identity", "stored record", lambda c, st: st.get_identity(), prep=mk_rec())
sc("Document.get_type_name", "stored record", lambda c, st: st.get_type_name(), prep=mk_rec())
sc("Document.modify", "stored record", lambda c, st: st.modify(), prep=mk_rec())
sc("Document.set", "one property on a modify()", lambda c, st: st.set("name", "z"), prep=lambda c: c.db.lookup_by_rid(c.fx.drids[8]).modify())


def _prep_save(c):
    r = c.db.lookup_by_rid(c.fx.drids[c.uid() % c.fx.n_docs]).modify()
    r.set("name", f"s{c.uid()}")
    c.db.begin()
    return r


def _prep_delete(c):
    i = c.uid()
    with c.db.transaction():
        c.sqlx("INSERT INTO D SET id = ?, name = 'del', val = 0", i)
    r = c.db.lookup_by_key("D", ["id"], [i])
    c.db.begin()
    return r


ctx.sqlx = lambda text, *args: fixture.sql(ctx.db, text, *args)
sc("Document.save", "modified stored record, in a transaction", lambda c, st: st.save(), prep=_prep_save, post=commit)
sc("Document.delete", "stored record, in a transaction", lambda c, st: st.delete(), prep=_prep_delete, post=commit)


def _new_doc(c, st):
    d = c.db.new_document("D")
    d.set("id", c.uid())
    d.set("name", "nd")
    return d.save()


sc("Database.new_document", "new_document + set x2 + save", _new_doc, prep=begin, post=rollback, covers=("Document.set", "Document.save"))


def _new_vertex(c, st):
    v = c.db.new_vertex("V")
    v.set("id", c.uid())
    return v.save()


sc("Database.new_vertex", "new_vertex + set + save", _new_vertex, prep=begin, post=rollback, covers=("Vertex.set", "Vertex.save"))


def _prep_edge(c):
    v1, v2 = c.db.lookup_by_rid(c.fx.vrids[1]), c.db.lookup_by_rid(c.fx.vrids[2])
    c.db.begin()
    return v1, v2


sc("Vertex.new_edge", "no properties, in a transaction", lambda c, st: st[0].new_edge("E", st[1]), prep=_prep_edge, post=rollback)
sc("Vertex.get_out_edges", "label E, 3 edges", lambda c, st: st.get_out_edges("E"), prep=mk_vertex(), units=3)
sc("Vertex.get_in_edges", "label E", lambda c, st: st.get_in_edges("E"), prep=mk_vertex(), units=3)
sc("Vertex.get_both_edges", "label E", lambda c, st: st.get_both_edges("E"), prep=mk_vertex(), units=6)
sc("Vertex.get_out_edges", "no label filter", lambda c, st: st.get_out_edges(), prep=mk_vertex(), units=3)
_EDGE = lambda c: c.db.lookup_by_rid(c.fx.vrids[3]).get_out_edges("E")[0]  # noqa: E731
sc("Edge.get_in", "stored edge", lambda c, st: st.get_in(), prep=_EDGE)
sc("Edge.get_out", "stored edge", lambda c, st: st.get_out(), prep=_EDGE)
sc("Database.get_java_database", "JVM object", lambda c, st: c.db.get_java_database(), expect="notnative")
sc("Document.get_java_document", "JVM object", lambda c, st: st.get_java_document(), prep=mk_rec(), expect="notnative")

# ----------------------------------------------------------------------------- transactions
sc("Database.begin", "begin only", lambda c, st: c.db.begin(), post=rollback)
sc("Database.commit", "empty transaction", lambda c, st: c.db.commit(), prep=begin)
sc("Database.rollback", "empty transaction", lambda c, st: c.db.rollback(), prep=begin)


def _with_txn(c, st):
    with c.db.transaction():
        pass


def _with_txn_insert(c, st):
    with c.db.transaction():
        c.db.command("sql", "INSERT INTO D SET id = ?, name = 'tx', val = 0", c.uid())


sc("Database.transaction", "with db.transaction(): pass", _with_txn, covers=("TransactionContext.__enter__", "TransactionContext.__exit__"))
sc("Database.transaction", "with ...: one INSERT command (commit incl.)", _with_txn_insert)
sc("Database.run_in_transaction", "empty fn", lambda c, st: c.db.run_in_transaction(lambda: None))
sc("Database.run_in_transaction", "fn with one INSERT command", lambda c, st: c.db.run_in_transaction(lambda: c.db.command("sql", "INSERT INTO D SET id = ?, name = 'rt', val = 0", c.uid())))

# ----------------------------------------------------------------------------- bulk loaders
sc("Database.insert_many", "100 dict rows", lambda c, st: c.db.insert_many("D", st), prep=lambda c: rows(100, c.block(100)), units=100)
sc("Database.insert_columns", "100 rows, numpy int/float + list str", lambda c, st: c.db.insert_columns("D", st), units=100,
   prep=lambda c: (lambda b: {"id": np.arange(b, b + 100, dtype=np.int64), "name": [f"k{b + k}" for k in range(100)], "val": np.linspace(0, 1, 100)})(c.block(100)))
sc("Database.insert_dataframe", "100-row pandas frame", lambda c, st: c.db.insert_dataframe("D", st), units=100, needs=("pandas", "pyarrow"),
   prep=lambda c: __import__("pandas").DataFrame(rows(100, c.block(100))))
sc("Database.insert_arrow", "100-row Arrow table", lambda c, st: c.db.insert_arrow("D", st), units=100, needs=("pyarrow",),
   prep=lambda c: __import__("pyarrow").Table.from_pylist(rows(100, c.block(100))))
sc("Database.graph_batch", "open and close an empty batch", lambda c, st: c.db.graph_batch(), post=lambda c, st, res: res.close(), covers=("GraphBatch.create",))
_GB = lambda c: c.db.graph_batch()  # noqa: E731
_close_gb = lambda c, st, res: st.close()  # noqa: E731
sc("GraphBatch.create_vertex", "one vertex", lambda c, st: st.create_vertex("V", id=c.uid()), prep=_GB, post=_close_gb)
def _edge_pairs(c, n):
    """n (source, "E", destination) arguments over the fixture's vertices, whatever their number (smoke fixtures are smaller)."""
    v = c.fx.vrids
    k = len(v) - 1
    return [v[i % k] for i in range(n)], "E", [v[i % k + 1] for i in range(n)]


sc("GraphBatch.new_vertex", "one vertex object", lambda c, st: st.new_vertex("V"), prep=_GB, post=_close_gb)
sc("GraphBatch.create_vertices", "100 vertices", lambda c, st: st.create_vertices("V", [{"id": c.uid() * 1000 + k} for k in range(100)]), prep=_GB, post=_close_gb, units=100)
sc("GraphBatch.new_edge", "one buffered edge by rid", lambda c, st: st.new_edge(c.fx.vrids[1], "E", c.fx.vrids[2]), prep=_GB, post=_close_gb)
sc("GraphBatch.new_edges", "100 buffered edges", lambda c, st: st.new_edges(*_edge_pairs(c, 100)), prep=_GB, post=_close_gb, units=100)


def _gb_with_edges(c):
    g = c.db.graph_batch()
    g.new_edges(*_edge_pairs(c, 100))
    return g


sc("GraphBatch.flush", "100 buffered edges", lambda c, st: st.flush(), prep=_gb_with_edges, post=_close_gb, units=100)
sc("GraphBatch.close", "100 buffered edges", lambda c, st: st.close(), prep=_gb_with_edges, units=100)
for nm in ("get_total_edges_created", "get_buffered_edge_count", "get_deferred_incoming_edge_count"):
    sc("GraphBatch." + nm, "idle batch", (lambda n: lambda c, st: getattr(st, n)())(nm), prep=_GB, post=_close_gb)


def _csv(c):
    p = os.path.join(WORK, f"imp-{c.uid()}.csv")
    with open(p, "w") as f:
        b = c.block(50)
        f.write("id,name,val\n" + "".join(f"{b + k},imp{k},{k}.5\n" for k in range(50)))
    return p


sc("Database.import_documents", "50-row CSV into a new type", lambda c, st: c.db.import_documents(st, "Imp" + str(c.uid())), prep=_csv, units=50)
sc("Database.export_database", "jsonl", lambda c, st: c.db.export_database(st, overwrite=True), prep=lambda c: os.path.join(WORK, f"exp-{c.uid()}.jsonl"))
sc("Database.export_to_csv", "10-row query", lambda c, st: c.db.export_to_csv(SEL10, st), prep=lambda c: os.path.join(WORK, f"exp-{c.uid()}.csv"), units=10)

# ----------------------------------------------------------------------------- schema
S = lambda c: c.db.schema  # noqa: E731
sc("Schema.exists_type", "present", lambda c, st: S(c).exists_type("D"))
sc("Schema.get_types", "all types", lambda c, st: S(c).get_types())
sc("Schema.get_type", "D", lambda c, st: S(c).get_type("D"))
sc("Schema.create_document_type", "new type", lambda c, st: S(c).create_document_type(f"SD{c.uid()}"))
sc("Schema.create_vertex_type", "new type", lambda c, st: S(c).create_vertex_type(f"SV{c.uid()}"))
sc("Schema.create_edge_type", "new type", lambda c, st: S(c).create_edge_type(f"SE{c.uid()}"))
sc("Schema.get_or_create_document_type", "existing", lambda c, st: S(c).get_or_create_document_type("D"))
sc("Schema.get_or_create_vertex_type", "existing", lambda c, st: S(c).get_or_create_vertex_type("V"))
sc("Schema.get_or_create_edge_type", "existing", lambda c, st: S(c).get_or_create_edge_type("E"))


def _scratch_type(c):
    n = f"ST{c.uid()}"
    c.db.schema.create_document_type(n)
    return n


def _scratch_prop(c):
    n = _scratch_type(c)
    c.db.schema.create_property(n, "p", a.PropertyType.STRING)
    return n


def _scratch_index(c):
    n = _scratch_prop(c)
    c.db.schema.create_index(n, ["p"])
    return n


sc("Schema.create_property", "STRING on a new type", lambda c, st: S(c).create_property(st, "p", a.PropertyType.STRING), prep=_scratch_type)
sc("Schema.get_or_create_property", "existing", lambda c, st: S(c).get_or_create_property(st, "p", a.PropertyType.STRING), prep=_scratch_prop)
sc("Schema.drop_property", "one property", lambda c, st: S(c).drop_property(st, "p"), prep=_scratch_prop)
sc("Schema.create_index", "LSM_TREE on one property", lambda c, st: S(c).create_index(st, ["p"]), prep=_scratch_prop)
sc("Schema.get_or_create_index", "existing", lambda c, st: S(c).get_or_create_index(st, ["p"]), prep=_scratch_index)
sc("Schema.get_indexes", "all indexes", lambda c, st: S(c).get_indexes())
sc("Schema.exists_index", "by name", lambda c, st: S(c).exists_index("D[id]"))
sc("Schema.get_index_by_name", "by name", lambda c, st: S(c).get_index_by_name("D[id]"))
sc("Schema.drop_index", "one index", lambda c, st: S(c).drop_index(f"{st}[p]"), prep=_scratch_index)
sc("Schema.drop_type", "one type", lambda c, st: S(c).drop_type(st), prep=_scratch_type)
sc("Schema.get_vector_index", "Doc[vec]", lambda c, st: S(c).get_vector_index("Doc", "vec"))
sc("Schema.list_vector_indexes", "all", lambda c, st: S(c).list_vector_indexes())

# ----------------------------------------------------------------------------- vector index (fixture index, cosine, quantization NONE, 300 x 16)
_VI = lambda c: c.fx.index  # noqa: E731
sc("VectorIndex.find_nearest", "python list, k=10", lambda c, st: st.find_nearest(c.fx.vecs[5].tolist(), k=10), prep=_VI, units=10)
sc("VectorIndex.find_nearest", "numpy float32, k=10", lambda c, st: st.find_nearest(c.fx.vecs[6], k=10), prep=_VI, units=10)
sc("VectorIndex.find_nearest_by_key", "key 5, k=10", lambda c, st: st.find_nearest_by_key(5, k=10), prep=_VI, units=10)
sc("VectorIndex.find_nearest_approximate", "non-PQ index", lambda c, st: st.find_nearest_approximate(c.fx.vecs[5].tolist(), k=10), prep=_VI, expect="raises")
for nm in ("get_size", "get_metadata", "get_stats", "get_quantization", "warm_up", "build_graph_now"):
    sc("VectorIndex." + nm, "idle", (lambda n: lambda c, st: getattr(st, n)())(nm), prep=_VI)

# ----------------------------------------------------------------------------- functions and events
sc("Database.register_function", "one-arg python function", lambda c, st: c.db.register_function(f"cf{c.uid()}", lambda x: x, min_args=1, max_args=1))
sc("Database.unregister_function", "registered function", lambda c, st: c.db.unregister_function(st), prep=lambda c: (lambda n: (c.db.register_function(n, lambda x: x, min_args=1, max_args=1), n)[1])(f"cu{c.uid()}"))
sc("Database.on", "after_create on D", lambda c, st: c.db.on("after_create", lambda r: None, "D"), post=lambda c, st, res: res.unregister() if hasattr(res, "unregister") else None)

# ----------------------------------------------------------------------------- async executor (own database, own executor)
AX = {}


def _ax(c):
    if "ax" not in AX:
        AX["fx"] = fixture.build(a, c.scratch("adb"), n_docs=5, n_vert=5, deg=1)
        AX["ax"] = AX["fx"].db.async_executor()
    return AX["ax"]


def _wait(c, st, res):
    AX["ax"].wait_completion()


sc("Database.async_executor", "get the executor", lambda c, st: (_ax(c), AX["fx"].db.async_executor())[1])
for nm, arg in (("set_parallel_level", 1), ("set_commit_every", 50), ("set_transaction_use_wal", True), ("set_transaction_sync", "no"), ("set_back_pressure", 50)):
    sc("AsyncExecutor." + nm, f"{nm}({arg!r})", (lambda n, v: lambda c, st: getattr(_ax(c), n)(v))(nm, arg))
for nm in ("get_parallel_level", "get_back_pressure", "get_commit_every", "is_transaction_use_wal", "get_transaction_sync", "get_thread_count", "is_processing", "is_pending", "is_closed"):
    sc("AsyncExecutor." + nm, "idle", (lambda n: lambda c, st: getattr(_ax(c), n)())(nm))


def _async_doc(c, st):
    d = AX["fx"].db.new_document("D")
    d.set("id", c.uid())
    d.set("name", "ad")
    return _ax(c).create_record(d, callback=lambda r: None)


sc("AsyncExecutor.create_record", "one document with callback (queue only)", _async_doc, post=_wait)
sc("AsyncExecutor.command", "one INSERT with callback (queue only)", lambda c, st: _ax(c).command("sql", "INSERT INTO D SET id = ?, name = 'ac', val = 0", callback=lambda r: None, args=(c.uid(),)), post=_wait)
sc("AsyncExecutor.query", "one SELECT with callback (queue only)", lambda c, st: _ax(c).query("sql", "SELECT FROM D WHERE id = ?", lambda r: None, args=(2,)), post=_wait)
sc("AsyncExecutor.scan_type", "type D, callback returns True", lambda c, st: _ax(c).scan_type("D", lambda r: True), post=_wait, units=5)
sc("AsyncExecutor.transaction", "empty block (queue only)", lambda c, st: _ax(c).transaction(lambda: None), post=_wait)
sc("AsyncExecutor.new_edge", "one edge by rid", lambda c, st: _ax(c).new_edge(st[0], "E", st[1]),
   prep=lambda c: (AX["fx"].db.lookup_by_rid(AX["fx"].vrids[0]), AX["fx"].db.lookup_by_rid(AX["fx"].vrids[1])) if _ax(c) else None, post=_wait)


def _queued(c):
    for k in range(20):
        _ax(c).command("sql", "INSERT INTO D SET id = ?, name = 'aw', val = 0", args=(c.uid(),))


sc("AsyncExecutor.wait_completion", "20 queued INSERTs", lambda c, st: AX["ax"].wait_completion(), prep=_queued, units=20)
sc("AsyncExecutor.on_ok", "register callback", lambda c, st: _ax(c).on_ok(lambda: None))
sc("AsyncExecutor.on_error", "register callback", lambda c, st: _ax(c).on_error(lambda e: None))
sc("AsyncExecutor.close", "idle executor", lambda c, st: AX["ax"].close(), prep=lambda c: _ax(c) and None)

# ----------------------------------------------------------------------------- settings that change state (last)
sc("Database.set_read_your_writes", "True", lambda c, st: c.db.set_read_your_writes(True))
sc("Database.set_wal_flush", "'no'", lambda c, st: c.db.set_wal_flush("no"))
sc("Database.set_auto_transaction", "False", lambda c, st: c.db.set_auto_transaction(False))


# ----------------------------------------------------------------------------- runner
def present(mod):
    return importlib.util.find_spec(mod) is not None


def measure(counter, s, phase, reps):
    runs, err = [], ""
    for _ in range(reps):
        st = None
        try:
            st = s["prep"](ctx) if s["prep"] else None
        except Exception as e:
            err = f"prep: {type(e).__name__}: {str(e)[:150]}"
            break
        gc.collect()
        counter.reset()
        b0 = sys.getallocatedblocks()
        t0 = pn()
        counter.start()
        res = None
        try:
            res = s["run"](ctx, st)
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:150]}"
        counter.stop()
        t1 = pn()
        b1 = sys.getallocatedblocks()
        runs.append((counter.crossings(), counter.memcpy, (t1 - t0) / 1e6, b1 - b0, counter.entries()))
        try:
            if s["post"]:
                s["post"](ctx, st, res)
            elif res is not None and type(res).__name__.endswith("ResultSet") and hasattr(res, "close"):
                res.close()
        except Exception as e:
            err = err or f"post: {type(e).__name__}: {str(e)[:150]}"
        if err:
            break
    return runs, err


def row_of(s, phase, runs, err):
    x = [r[0] for r in runs] or [0]
    ent = runs[-1][4] if runs else {}
    if err and s["expect"] in ("raises", "notnative"):
        status = "expected-raise: " + err
    elif err:
        status = "ERROR: " + err
    else:
        status = "ok"
    med = int(statistics.median(x))
    return [KIND, s["label"].split(".")[0], s["label"].split(".", 1)[1], s["scenario"], phase, s["units"], med, min(x), max(x), f"{med / s['units']:.2f}",
            int(statistics.median([r[1] for r in runs] or [0])), f"{statistics.median([r[2] for r in runs] or [0]):.3f}", int(statistics.median([r[3] for r in runs] or [0])),
            status.replace("\t", " ").replace("\n", " "), ";".join(f"{k}={v}" for k, v in sorted(ent.items(), key=lambda kv: -kv[1]))]


def main():
    fx = fixture.build(a, os.path.join(WORK, "main"), n_docs=200, n_vert=60, deg=3, n_vec=300, dim=16)
    ctx.db, ctx.fx = fx.db, fx
    counter = make_counter(KIND)
    counter.attach()
    problems = selfcheck(a, KIND, counter)
    for p in problems:
        log("CHECK FAILED " + p)
    if problems:
        return 3
    log(f"census: wheel={KIND} version={a.__version__} file={a.__file__} counter={type(counter).__name__} scenarios={len(SC)} warm={WARM}")
    header = ["wheel", "class", "method", "scenario", "phase", "units", "crossings", "cross_min", "cross_max", "crossings_per_unit", "memcpy_calls", "wall_ms", "pyblocks_net", "status", "entries"]
    out_rows, errors = [], 0
    covered = set()
    for s in SC:
        if s["only"] and s["only"] != KIND:
            continue
        miss = [m for m in s["needs"] if not present(m)]
        if miss:
            r = row_of(s, "first", [], "")
            r[13], r[14] = "SKIPPED: missing " + ",".join(miss), ""
            out_rows.append(r)
            continue
        covered.update(s["covers"])
        for phase, reps in (("first", 1), ("warm", WARM)):
            runs, err = measure(counter, s, phase, reps)
            r = row_of(s, phase, runs, err)
            out_rows.append(r)
            if r[13].startswith("ERROR"):
                errors += 1
                log(f"  {r[13]}  <- {s['label']} | {s['scenario']} ({phase})")
                break
    counter.detach()
    # coverage of the live classes (what a user can call) against the scenario labels
    live = {
        "Database": type(fx.db),
        "ResultSet": type(fx.db.query("sql", SEL1)),
        "Result": type(fx.db.query("sql", SEL1).first()),
        "Document": type(fx.db.lookup_by_rid(fx.drids[0])),
        "Vertex": type(fx.db.lookup_by_rid(fx.vrids[0])),
        "Edge": type(fx.db.lookup_by_rid(fx.vrids[3]).get_out_edges("E")[0]),
        "VectorIndex": type(fx.index),
        "GraphBatch": type(fx.db.graph_batch()),
        "AsyncExecutor": type(AX["ax"]) if "ax" in AX else None,
        "Schema": type(fx.db.schema),
    }
    record_names = {"Document", "Vertex", "Edge"}
    cov_rows = []
    for short, cls in live.items():
        if cls is None:
            continue
        for name, v in inspect.getmembers(cls):
            if name.startswith("_") or not (callable(v) or isinstance(v, property)):
                continue
            key = f"{short}.{name}"
            ok = key in covered or (short in record_names and any(f"{r}.{name}" in covered for r in record_names))
            if not ok and short == "Database" and f"Database.{name}" in covered:
                ok = True
            if not ok:
                cov_rows.append([KIND, short, name, "SKIPPED-BY-DESIGN: " + SKIP_BY_DESIGN[key] if key in SKIP_BY_DESIGN else "NOT COVERED"])
    with open(os.path.join(OUT, f"census-{KIND}.tsv"), "w") as f:
        f.write("\t".join(header) + "\n")
        for r in out_rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    with open(os.path.join(OUT, f"coverage-{KIND}.tsv"), "w") as f:
        f.write("wheel\tclass\tmethod\tstatus\n")
        for r in cov_rows:
            f.write("\t".join(r) + "\n")
    uncovered = sum(1 for r in cov_rows if r[3] == "NOT COVERED")
    log(f"census: wheel={KIND} rows={len(out_rows)} errors={errors} not_covered={uncovered} skipped_by_design={len(cov_rows) - uncovered}")
    with open(os.path.join(OUT, f"census-{KIND}.log"), "w") as f:
        f.write("\n".join(LOG) + "\n")
    if not out_rows:
        return 4
    return 5 if errors else 0


if __name__ == "__main__":
    rc = 1
    try:
        rc = main()
    finally:
        sys.stdout.flush()
    # the native isolate has no tear-down (BACKLOG N-18) and a JVM with non-daemon async threads can hang on exit: leave without cleanup
    os._exit(rc)

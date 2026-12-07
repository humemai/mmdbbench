"""#9242 through the Python bindings: does GraphBatch resolve a transaction the caller opened?

Each case: the caller begins a transaction, saves one Note, calls one GraphBatch method,
asks whether a transaction is still active, rolls back, and counts its Note. A Note that is
still there after the rollback was committed by the GraphBatch call.
"""

import os
import shutil
import sys
import tempfile
from datetime import datetime

import arcadedb_embedded as arcadedb
import jpype

PAYLOAD = "x" * 4000


def wal_bytes(db):
    tm = db._java_db.getTransactionManager()
    return int(tm.getStats().get("bytesWritten"))


def notes(db, tag):
    return db.query("sql", "SELECT count(*) AS c FROM Note WHERE tag = ?", tag).first().get("c")


def note(db, tag):
    db.new_document("Note").set("tag", tag).set("p", PAYLOAD).save()


def case(db, tag, call, desc):
    w0 = wal_bytes(db)
    db.begin()
    note(db, tag)
    err = None
    try:
        call()
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {str(e)[:160]}"
    active = db.is_transaction_active()
    rb = "ok"
    try:
        db.rollback()
    except Exception as e:  # noqa: BLE001
        rb = f"raised {type(e).__name__}: {str(e)[:120]}"
    w1 = wal_bytes(db)
    print(
        f"{tag:4s} {desc}: error={err}; tx active after call={active}; rollback {rb}; "
        f"WAL +{w1 - w0:,} bytes; Note rows after rollback={notes(db, tag)}"
    )


def main(path):
    if os.path.exists(path):
        shutil.rmtree(path)
    db = arcadedb.create_database(path)
    Constants = jpype.JClass("com.arcadedb.Constants")
    print(f"engine {Constants.getRawVersion()} {Constants.getBuildNumber()}, java {jpype.java.lang.System.getProperty('java.version')}")
    print(f"arcadedb_embedded from {os.path.dirname(arcadedb.__file__)}")
    db.command("sql", "CREATE VERTEX TYPE V")
    db.command("sql", "CREATE EDGE TYPE E")
    db.command("sql", "CREATE DOCUMENT TYPE Note")

    # W0: the caller alone
    w0 = wal_bytes(db)
    with db.transaction():
        note(db, "W0")
    print(f"W0   caller alone (with db.transaction(): save Note) -> WAL +{wal_bytes(db) - w0:,} bytes")

    with db.graph_batch(parallel_flush=False) as batch:
        w0 = wal_bytes(db)
        with db.transaction():
            note(db, "Wpre")
        print(f"Wpre batch open, before its first call, caller transaction (save Note, commit) -> WAL +{wal_bytes(db) - w0:,} bytes")
        case(db, "A", lambda: batch.create_vertices("V", 2), "create_vertices(V, 2) [int]")
        case(db, "A2", lambda: batch.create_vertices("V", [{"x": 1}, {"x": 2}]), "create_vertices(V, rows) [json bulk]")
        case(db, "A3", lambda: batch.create_vertices("V", [{"t": datetime(2026, 10, 5)}, None]), "create_vertices(V, rows) [property matrix]")
        case(db, "E1", lambda: batch.create_vertex("V", x=9), "create_vertex(V, x=9) [control]")

        # W4: a later caller transaction on the same thread, batch still open
        w0 = wal_bytes(db)
        with db.transaction():
            note(db, "W4")
        print(f"W4   batch open, later caller transaction (save Note, commit) -> WAL +{wal_bytes(db) - w0:,} bytes")

        # B: with db.transaction() whose body raises after create_vertices
        try:
            with db.transaction():
                note(db, "B")
                batch.create_vertices("V", 2)
                print(f"B    inside with db.transaction(), after create_vertices: tx active={db.is_transaction_active()}")
                raise RuntimeError("caller aborts")
        except RuntimeError:
            pass
        except Exception as e:  # noqa: BLE001
            print(f"B    __exit__ raised {type(e).__name__}: {str(e)[:160]}")
        print(f"B    with-block raised, rollback by __exit__: Note rows={notes(db, 'B')}")

        # B2: with db.transaction() whose body ends normally after create_vertices
        try:
            with db.transaction():
                note(db, "B2")
                batch.create_vertices("V", 2)
            print("B2   with-block exited normally")
        except Exception as e:  # noqa: BLE001
            print(f"B2   with-block exit raised {type(e).__name__}: {str(e)[:200]}")
        print(f"B2   Note rows={notes(db, 'B2')}")

        rids = batch.create_vertices("V", 4)
        case(db, "C1", lambda: (batch.new_edge(rids[0], "E", rids[1]), batch.flush()), "new_edge + flush()")
        case(db, "C1b", lambda: batch.new_edges(rids[:2], "E", rids[2:]), "new_edges (2) [no flush, control]")
        # leave nothing buffered for the next cases
        batch.flush()

    # C2: buffer full, flush by new_edges itself
    with db.graph_batch(parallel_flush=False, batch_size=2) as batch:
        rids = batch.create_vertices("V", 4)
        case(db, "C2", lambda: batch.new_edges(rids[:3], "E", rids[1:]), "new_edges (3) with batch_size=2")

    # C3: close() inside the caller's transaction
    batch = db.graph_batch(parallel_flush=False)
    rids = batch.create_vertices("V", 2)
    case(db, "C3", lambda: (batch.new_edge(rids[0], "E", rids[1]), batch.close()), "new_edge + close()")

    # C4: the with-block of graph_batch exits inside the caller's transaction
    def c4():
        with db.graph_batch(parallel_flush=False) as b:
            r = b.create_vertices("V", 2)
            b.new_edge(r[0], "E", r[1])

    case(db, "C4", c4, "whole with db.graph_batch() block inside caller tx")

    # D: the retry path. The engine's own test hook fails the first commit attempt with a
    # retryable ConcurrentModificationException.
    GB = jpype.JClass("com.arcadedb.graph.GraphBatch")
    if not hasattr(GB, "TEST_BEFORE_VERTEX_COMMIT_HOOK"):
        print("D    skipped: this engine has no GraphBatch.TEST_BEFORE_VERTEX_COMMIT_HOOK")
        GB = None
    CME = jpype.JClass("com.arcadedb.exception.ConcurrentModificationException")

    @jpype.JImplements("java.util.function.IntConsumer")
    class FailFirst:
        @jpype.JOverride
        def accept(self, attempt):
            if attempt == 1:
                raise CME("test: first commit attempt fails")

    with db.graph_batch(parallel_flush=False, **({"commit_retry_delay_ms": 1} if GB else {})) as batch:
      if GB is not None:
        GB.TEST_BEFORE_VERTEX_COMMIT_HOOK = FailFirst()
        try:
            case(db, "D", lambda: batch.create_vertices("V", 2), "create_vertices(V, 2), first commit attempt retryable failure")
        finally:
            GB.TEST_BEFORE_VERTEX_COMMIT_HOOK = None

    w0 = wal_bytes(db)
    with db.transaction():
        note(db, "W5")
    print(f"W5   after close(), caller transaction (save Note, commit) -> WAL +{wal_bytes(db) - w0:,} bytes")

    db.close()
    db = arcadedb.open_database(path)
    tags = sorted(r.get("tag") for r in db.query("sql", "SELECT tag FROM Note"))
    print(f"after close and reopen: Notes {len(tags)} {tags}")
    db.close()


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="r9242-")
    main(os.path.join(base, "db"))

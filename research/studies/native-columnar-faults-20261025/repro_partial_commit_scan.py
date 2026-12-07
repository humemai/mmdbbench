"""A scan that overlaps a multi-page commit returns part of the commit, at READ_COMMITTED and at REPEATABLE_READ.

  pip install arcadedb-embedded==26.10.2.post1        (the JVM wheel; the engine is the one of arcadedb-engine 26.10.2)
  python repro_partial_commit_scan.py READ_COMMITTED|REPEATABLE_READ [none]

One thread commits 20 transactions of 10,000 INSERTs each (plain SQL, no bulk API). Four threads scan the type in a loop, each scan in its own
transaction at the level given (or on its own, outside a transaction, with "none" as the second argument). After every commit the table holds a
whole number of chunks, so a scan that returns m rows with m % 10000 != 0 saw part of a commit.
"""
import os, sys, tempfile, threading, collections

os.environ.setdefault("ARCADEDB_JVM_ARGS", "-Xmx1g")
import arcadedb_embedded as arcadedb

LEVEL = sys.argv[1] if len(sys.argv) > 1 else "REPEATABLE_READ"
OUTSIDE = len(sys.argv) > 2 and sys.argv[2] == "none"
C, CHUNKS, READERS = 10_000, 20, 4

db = arcadedb.create_database(os.path.join(tempfile.mkdtemp(), "db"))
db.command("sql", "CREATE DOCUMENT TYPE T")
db.command("sql", "CREATE PROPERTY T.id INTEGER")
db.command("sql", "CREATE PROPERTY T.txt STRING")
print("buckets of T:", db.query("sql", "SELECT buckets FROM schema:types WHERE name = 'T'").to_list()[0]["buckets"])

stop = threading.Event()
lock = threading.Lock()
scans, partial = [0], collections.Counter()


def reader():
    while not stop.is_set():
        if not OUTSIDE:
            db.command("sql", f"BEGIN ISOLATION {LEVEL}")
        try:
            m = len(db.query("sql", "SELECT id FROM T").to_list())
        finally:
            if not OUTSIDE:
                db.rollback()
        with lock:
            scans[0] += 1
            if m % C:
                partial[m] += 1


threads = [threading.Thread(target=reader, daemon=True) for _ in range(READERS)]
for t in threads:
    t.start()
for k in range(CHUNKS):
    with db.transaction():
        for i in range(k * C, (k + 1) * C):
            db.command("sql", "INSERT INTO T SET id = ?, txt = ?", i, "row-%d-%s" % (i, "x" * 40))
stop.set()
for t in threads:
    t.join()
print(f"{arcadedb.__version__} {'outside a transaction' if OUTSIDE else LEVEL}: {scans[0]} scans, {sum(partial.values())} saw part of a commit, "
      f"e.g. m = {[m for m, _ in partial.most_common(5)]} (final count {db.query('sql', 'SELECT count(*) AS c FROM T').to_list()[0]['c']})")
db.close()

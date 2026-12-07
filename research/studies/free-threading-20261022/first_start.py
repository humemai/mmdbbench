
import os, sys, threading
import arcadedb_embedded as arcadedb
n = int(sys.argv[1]); tmp = sys.argv[2]
barrier = threading.Barrier(n); errors = []
def run(tid):
    try:
        barrier.wait()
        with arcadedb.create_database(os.path.join(tmp, f"d{tid}")) as db:
            db.command("sql", "CREATE DOCUMENT TYPE T")
            with db.transaction():
                db.command("sql", "INSERT INTO T SET a = ?", tid)
            assert db.query("sql", "SELECT a FROM T").first().get("a") == tid
    except BaseException as e:
        errors.append((tid, repr(e)))
ts = [threading.Thread(target=run, args=(t,)) for t in range(n)]
[t.start() for t in ts]; [t.join() for t in ts]
print("FIRST_START", "ERRORS" if errors else "OK", errors[:3], flush=True)
os._exit(1 if errors else 0)  # JPype 1.7.1 hangs at exit once a non-main thread has called Java

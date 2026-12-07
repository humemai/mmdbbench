"""Does db.set_wal_flush() reach commits made on other threads, and does -Darcadedb.txWalFlush reach all of them?

    strace -f -e trace=fsync,fdatasync -o <out> python wal_thread_probe.py <arm> <dir>
      arm = setter : set_wal_flush('yes_nometadata') on the main thread only, JVM default otherwise
      arm = jvmflag: -Darcadedb.txWalFlush=1 at JVM start, no set_wal_flush call
Each thread commits N one-record transactions; the script prints each thread's native id so the strace lines can
be attributed.
"""
import os, sys, threading, time
import arcadedb_embedded as arcadedb

arm, d = sys.argv[1], sys.argv[2]
N = 200
kw = {"jvm_args": "-Darcadedb.txWalFlush=1"} if arm == "jvmflag" else None
db = arcadedb.create_database(os.path.join(d, "db"), jvm_kwargs=kw)
db.command("sql", "CREATE DOCUMENT TYPE T")
if arm == "setter":
    db.set_wal_flush("yes_nometadata")


def commits(label):
    t = time.perf_counter()
    for i in range(N):
        with db.transaction():
            db.command("sql", "INSERT INTO T SET k = ?", i)
    print(f"THREAD {label} tid={threading.get_native_id()} {N} commits in {(time.perf_counter() - t) * 1000 / N:.2f} ms each", flush=True)


commits("main")
w = threading.Thread(target=commits, args=("worker",))
w.start(); w.join()
print("COUNT", db.query("sql", "SELECT count(*) AS n FROM T").to_list()[0]["n"], flush=True)
db.close()

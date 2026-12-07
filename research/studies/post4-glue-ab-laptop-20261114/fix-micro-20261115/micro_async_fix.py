# micro: one fresh async executor, one record, wait_completion: the per-call fixed cost (us), post3 against the PR 393 candidate; and what a bare thread start costs here
import sys, time, tempfile, threading, statistics
import arcadedb as a
d = tempfile.mkdtemp(prefix="micro-async-")
db = a.create_database(d + "/db")
db.command("sql", "CREATE DOCUMENT TYPE T")
PC = time.perf_counter
def one(n_rec, reps):
    out = []
    for _ in range(reps):
        docs = []
        for i in range(n_rec):
            x = db.new_document("T"); x.set("a", i); x.set("s", f"s{i}"); docs.append(x)
        ex = db.async_executor()
        t0 = PC()
        for x in docs:
            ex.create_record(x)
        ex.wait_completion()
        out.append((PC() - t0) * 1e6)
    return statistics.median(out)
for _ in range(30):
    one(1, 1)
res = {n: one(n, 300 if n < 10 else 100) for n in (1, 2, 4, 8, 16, 32, 33, 34, 36, 40, 48, 64, 100)}
t = []
for _ in range(300):
    t0 = PC(); th = threading.Thread(target=lambda: None, daemon=True); th.start(); t.append((PC() - t0) * 1e6)
print(sys.argv[1], "median us per executor-call (create + wait):", {k: round(v, 1) for k, v in res.items()}, "| bare thread start:", round(statistics.median(t), 1))
db.close()

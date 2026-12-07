# micro: one fresh async executor, N records, wait_completion (us per executor-call): post3 against a PR 393 wheel; argv[1] = label, argv[2] = optional _ASYNC_DIRECT override, argv[3] = optional _ASYNC_FRAME_MIN override
import sys, time, tempfile, threading, statistics
import arcadedb as a
if len(sys.argv) > 2 and sys.argv[2]:
    from arcadedb._native import extras
    extras._ASYNC_DIRECT = int(sys.argv[2])
    if len(sys.argv) > 3 and sys.argv[3]:
        extras._ASYNC_FRAME_MIN = int(sys.argv[3])
d = tempfile.mkdtemp(prefix="micro-async2-")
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
SIZES = (1, 32, 33, 48, 64, 95, 96, 97, 100, 128, 159, 160, 200, 1000)
res = {n: one(n, 300 if n < 10 else (100 if n <= 200 else 40)) for n in SIZES}
print(sys.argv[1], "median us per executor-call (create + wait):", {k: round(v, 1) for k, v in res.items()})
db.close()

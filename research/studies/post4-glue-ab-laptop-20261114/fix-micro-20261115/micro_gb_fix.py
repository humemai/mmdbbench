# micro: create_vertices calls of n scalar rows inside ONE open graph_batch (us per call), post3 against the PR 390 candidate wheel, native
import sys, time, tempfile, statistics, logging
import arcadedb as a
d = tempfile.mkdtemp(prefix="micro-gb-")
db = a.create_database(d + "/db")
db.command("sql", "CREATE VERTEX TYPE V")
db.command("sql", "CREATE PROPERTY V.i LONG")
PC = time.perf_counter
base = [0]
def rows(n):
    b = base[0]; base[0] += n
    return [{"i": b + j, "s": f"s{b + j}", "d": (b + j) / 4.0, "b": j % 2 == 0} for j in range(n)]
res = {}
with db.graph_batch() as gb:
    for _ in range(200):
        gb.create_vertices("V", rows(1))
    for n in (1, 2, 4, 8, 16, 32, 48, 63, 64, 65, 100):
        reps = 600 if n < 10 else 250
        out = []
        for _ in range(reps):
            r = rows(n)
            t0 = PC(); gb.create_vertices("V", r); out.append((PC() - t0) * 1e6)
        res[n] = statistics.median(out)
print(sys.argv[1], "median us per create_vertices call (one open graph_batch):", {k: round(v, 1) for k, v in res.items()})
db.close()

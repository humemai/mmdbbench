import sqlite3, time, os, sys
p=os.path.expanduser('~/fsynccount/s.db')
for f in (p, p+'-wal', p+'-shm'):
    try: os.remove(f)
    except FileNotFoundError: pass
cx=sqlite3.connect(p, isolation_level=None); cx.execute("PRAGMA journal_mode=WAL"); cx.execute("PRAGMA synchronous=FULL")
cx.execute("CREATE TABLE doc (k INTEGER PRIMARY KEY, v TEXT)")
n=int(sys.argv[1]); t=time.perf_counter()
for i in range(n):
    cx.execute("BEGIN"); cx.execute("INSERT INTO doc VALUES (?, ?)", (i, f"value-{i}")); cx.execute("COMMIT")
if n: print(f"RESULT sqlite commits={n} mean={(time.perf_counter()-t)*1000/n:.3f} ms")

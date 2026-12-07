"""boundary.py MODE DBDIR: where does the embedded time series q_high go? (gap triage 2026-10-16: arcadedb_ts_native 7,118 ms vs the served arm 1,826 ms at ts1000)
build: 1000 hosts x 25,920 points (10 s step), uu uniform 0..100, the lane's TIMESERIES DDL, columnar append_samples like the lane.
time:  the lane's q_high text, five ways per round, interleaved: engine only (count over the same subquery), to_list() (the lane),
       row iteration without conversion, to_json_list(), count of rows returned. VALUE <name> <ms> lines.
REMOVE WHEN: the embedded high-usage gap is explained, filed, or dropped."""
import sys, time, statistics
import numpy as np
import arcadedb_embedded as adb

mode, path = sys.argv[1], sys.argv[2]
HOSTS, PER, T0, HIGH = 1000, 25920, 1767225600, 90.0
Q = f"SELECT host, ts, uu FROM Point WHERE ts >= {T0*1000} AND ts < {(T0+43200)*1000} AND uu > {HIGH}"
if mode == "build":
    rng = np.random.default_rng(7)
    db = adb.create_database(path)
    db.command("sql", "CREATE TIMESERIES TYPE Point TIMESTAMP ts TAGS (host STRING) FIELDS (uu DOUBLE, us DOUBLE, ui DOUBLE) COMPACTION_INTERVAL 1 HOURS")
    ex = db.async_executor()
    t = time.time()
    steps = np.arange(PER, dtype=np.int64) * 10_000 + T0 * 1000
    for h in range(HOSTS):
        host = [f"host_{h}"] * PER
        ex.append_samples("Point", steps, host, rng.uniform(0, 100, PER), rng.uniform(0, 100, PER), rng.uniform(0, 100, PER), primitive=True)
    ex.wait_completion()
    print(f"built {HOSTS*PER} points in {time.time()-t:.1f} s")
    db.close()
else:
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    db = adb.open_database(path)
    def eng():   return db.query("sql", f"SELECT count(*) AS n FROM ({Q})").to_list()[0]["n"]
    def tolist(): return len(db.query("sql", Q).to_list())
    def itr():
        n = 0
        for _ in db.query("sql", Q): n += 1
        return n
    def tojson(): return len(db.query("sql", Q).to_json_list())
    arms = {"engine_count": eng, "to_list": tolist, "iterate": itr, "to_json_list": tojson}
    for k, f in arms.items(): print("WARM", k, f())
    res = {k: [] for k in arms}
    for r in range(reps):
        order = list(arms) if r % 2 == 0 else list(reversed(arms))
        for k in order:
            t = time.perf_counter(); n = arms[k](); res[k].append((time.perf_counter() - t) * 1000)
    for k, v in res.items(): print(f"VALUE {k} median {statistics.median(v):.0f} ms  min {min(v):.0f}  max {max(v):.0f}")
    db.close()

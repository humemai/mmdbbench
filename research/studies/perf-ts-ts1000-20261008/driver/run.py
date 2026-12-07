import sys, time, json, hashlib, datetime, statistics, arcadedb_embedded as a
arm, dbdir = sys.argv[1], sys.argv[2]
ITERS = int(sys.argv[3]) if len(sys.argv) > 3 else 3
db = a.open_database(dbdir, jvm_kwargs={"heap_size": "5g", "jvm_args": "-Xms5g"})
T0 = 1767225600; HIGH = 90.0
if arm == "native":
    lo, hi = T0*1000, (T0+43200)*1000
    qs = {"groupby": f"SELECT host, ts.timeBucket('1h', ts) AS h, avg(uu) AS v FROM Point WHERE ts >= {lo} AND ts < {hi} GROUP BY host, h ORDER BY host, h",
          "high": f"SELECT host, ts, uu FROM Point WHERE ts >= {lo} AND ts < {hi} AND uu > {HIGH}"}
    scale = 1
else:
    lo, hi = T0, T0+43200
    qs = {"groupby": f"SELECT host, (ts - ts % 3600) AS h, avg(uu) AS v FROM Point WHERE ts >= {lo} AND ts < {hi} GROUP BY host, h ORDER BY host, h",
          "high": f"SELECT host, ts, uu FROM Point WHERE ts >= {lo} AND ts < {hi} AND uu > {HIGH}"}
    scale = 1000
proxy = {"groupby": None, "high": f"SELECT count(*) AS c FROM (SELECT host, ts, uu FROM Point WHERE ts >= {lo} AND ts < {hi} AND uu > {HIGH})"}
def norm(v):
    if isinstance(v, datetime.datetime):
        if v.tzinfo is None: v = v.replace(tzinfo=datetime.timezone.utc)
        return int(v.timestamp()*1000)//scale
    if isinstance(v, float): return round(v, 6)
    return v
def rows_of(r, path):
    if path == "to_arrow":
        r = r.to_pylist()
    out = []
    for d in r:
        d = dict(d) if not isinstance(d, dict) else d
        out.append(tuple(norm(d[k]) if k != "ts" and k != "h" else (norm(d[k]) if isinstance(d[k], datetime.datetime) else (d[k]//scale if scale == 1 and False else d[k])) for k in sorted(d)))
    return sorted(out, key=repr)
import os
paths = ["to_arrow", "to_list", "to_json_list"]
ONLY = os.environ.get("ONLY")
if ONLY == "high":
    paths = ["to_list", "to_arrow"]
res = {"arm": arm, "version": a.__version__}
for qn, q in qs.items():
    if ONLY and qn != ONLY: continue
    for p in paths:
        digest = None
        ws, cs, qms, rms = [], [], [], []
        for i in range(ITERS + 1):
            w0 = time.perf_counter(); c0 = time.process_time()
            rs = db.query("sql", q); w1 = time.perf_counter()
            r = getattr(rs, p)()
            w2 = time.perf_counter(); c1 = time.process_time()
            if i == 0:
                n = len(r) if p != "to_arrow" else r.num_rows
                digest = hashlib.sha256(repr(rows_of(r, p)).encode()).hexdigest()[:16]
                continue   # first iteration is this path's warm-up
            ws.append((w2-w0)*1e3); cs.append((c1-c0)*1e3); qms.append((w1-w0)*1e3); rms.append((w2-w1)*1e3)
        res[f"{qn}.{p}"] = {"wall": statistics.median(ws), "cpu": statistics.median(cs), "query": statistics.median(qms), "read": statistics.median(rms), "rows": n, "digest": digest}
    if proxy[qn] and not ONLY:
        ws = []
        for i in range(ITERS + 1):
            w0 = time.perf_counter(); db.query("sql", proxy[qn]).to_list();
            if i: ws.append((time.perf_counter()-w0)*1e3)
        res[f"{qn}.engine_count_proxy"] = {"wall": statistics.median(ws)}
print("RESULT " + json.dumps(res))
db.close()

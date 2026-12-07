#!/usr/bin/env python3
"""Part 2, time-series lane: the six published queries through OUR adapters with HOST, T0, HIGH, ORDERLIMIT_N varied.

One arm per process (VARIANT_ARM = doc | native | sqlite | duckdb). The corpus
is the lane's own (l4_tsbs.parse_lp on the TSBS cpu file, capped by the lane's
BENCH_TS_LIMIT), loaded by the lane's adapter (ArcadeTS: Point documents, the
(host, ts) UNIQUE index, insert_many; ArcadeNativeTS: the TIMESERIES type through
append_samples; SQLiteTS; DuckTS). Every query is the adapter's own method,
which reads the module globals HOST, T0, HIGH, ORDERLIMIT_N at call time, so a
variant is a rebinding of those globals and nothing else. Answers are kept as
native values and digested with the lane's Q_DIGEST (coercions for seconds,
milliseconds, and datetimes). ts_cmp.py compares the arms.

    in an ArcadeDB image:  VARIANT_ARM=doc BENCH_TS_LIMIT=600000 python /scripts/ts_diff.py /out/ts_diff_doc_<arm>.json
    on the host (DuckDB):  VARIANT_ARM=duckdb ... uv run --with duckdb==1.5.4 --with pyarrow python ts_diff.py out.json
"""
import json
import os
import sys
import time

WORK = os.environ.get("TS_WORK", "/work")
sys.path.insert(0, WORK)
import bench_common  # noqa: E402
import l4_tsbs as L  # noqa: E402

OUT = sys.argv[1]
ARM = os.environ.get("VARIANT_ARM", "doc")
DBDIR = os.environ.get("TS_DBDIR", "/tmp")
T00 = L.T0
T0S = [T00, T00 - 3600, T00 - 86400, T00 + 7, T00 + 1800, T00 + 36000, T00 + 43200 + 59]
HOSTS = ["host_42", "host_0", "host_4", "host_99", "host_100", "HOST_42"]
HIGHS = [90.0, 0.0, 50.0, 89.5, 89.0, 99.0, 100.0, -1.0]
NS = [5, 1, 12, 13, 100]
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def native(rows):
    out = []
    for r in rows or []:
        if hasattr(r, "keys"):
            out.append({k: (v if isinstance(v, (int, float, str, type(None))) else str(v)) for k, v in dict(r).items()})
        else:
            out.append([v if isinstance(v, (int, float, str, type(None))) else str(v) for v in r])
    return out


def adapter():
    if ARM == "doc":
        return L.ArcadeTS()
    if ARM == "native":
        return L.ArcadeNativeTS()
    if ARM == "sqlite":
        class S(L.SQLiteTS):
            def connect(self):
                import sqlite3
                self._sqlite3 = sqlite3
                self.cx = sqlite3.connect(os.path.join(DBDIR, "l4_sqlite.db"))
                self.cx.execute("PRAGMA journal_mode=WAL")
                self.cx.execute("PRAGMA synchronous=NORMAL")
        return S()
    if ARM == "duckdb":
        class D(L.DuckTS):
            def connect(self):
                import duckdb
                self._duckdb = duckdb
                self.cx = duckdb.connect(os.path.join(DBDIR, "l4_duck.db"))
                self.cx.execute(f"PRAGMA threads={len(os.sched_getaffinity(0))}")
        return D()
    raise SystemExit(ARM)


def variants():
    v = []
    for h in HOSTS:
        v.append(("q_last", dict(HOST=h)))
    for h in HOSTS[:5]:
        for t in T0S:
            v.append(("q_range", dict(HOST=h, T0=t)))
    for t in T0S:
        v.append(("q_global", dict(T0=t)))
        v.append(("q_groupby", dict(T0=t)))
    for t in T0S[:3] + [T00 + 1800, T00 + 36000]:
        for x in HIGHS:
            v.append(("q_high", dict(T0=t, HIGH=x)))
    for t in T0S:
        for n in NS:
            v.append(("q_orderlimit", dict(T0=t, ORDERLIMIT_N=n)))
    return v


def main():
    pts = L.parse_lp(L.lp_path(os.environ.get("TS_SCALE", "ts100")))
    res = {"arm": ARM, "limit": L.LIMIT, "n_points": len(pts), "lp": L.lp_path(os.environ.get("TS_SCALE", "ts100")),
           "ts_min": min(p[1] for p in pts), "ts_max": max(p[1] for p in pts),
           "hosts": len({p[0] for p in pts}), "answers": {}}
    log("parsed", res["n_points"], res["hosts"], res["ts_min"], res["ts_max"])
    b = adapter()
    b.connect()
    if ARM in ("doc", "native"):
        import jpype
        res["engine"] = str(jpype.JClass("com.arcadedb.Constants").getVersion())
    else:
        res["engine"] = b.version()
    log("engine", res["engine"])
    t = time.time()
    b.ingest(pts)
    if hasattr(b, "settle"):
        b.settle()
    res["ingest_s"] = round(time.time() - t, 1)
    del pts
    log("ingested", res["ingest_s"])
    saved = {k: getattr(L, k) for k in ("HOST", "T0", "HIGH", "ORDERLIMIT_N")}
    for qn, params in variants():
        for k, val in saved.items():
            setattr(L, k, val)
        for k, val in params.items():
            setattr(L, k, val)
        key = qn + "|" + ",".join(f"{k}={params[k]}" for k in sorted(params))
        try:
            rows = getattr(b, qn)()
            kw = dict(L.Q_DIGEST[qn])
            if qn == "q_orderlimit":
                kw = dict(kw)
            res["answers"][key] = {"digest": bench_common.result_digest(rows, **kw), "rows": native(rows)}
        except Exception as e:  # noqa: BLE001
            res["answers"][key] = {"error": f"{type(e).__name__}: {str(e)[:300]}"}
    for k, val in saved.items():
        setattr(L, k, val)
    log("queries", len(res["answers"]))
    with open(OUT, "w") as f:
        json.dump(res, f, default=str)
    log("wrote", OUT)
    try:
        b.close()
    except Exception:  # noqa: BLE001
        pass
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        os._exit(1)

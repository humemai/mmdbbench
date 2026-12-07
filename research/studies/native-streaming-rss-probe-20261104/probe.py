"""REMOVE WHEN: the TA-11 verdict (native streaming results) is recorded in BACKLOG-bindings.md and the study native-streaming-ab-laptop-20261104 is finished or dropped.
probe.py load DB N | probe.py read DB PATH N [tm]: ONE phase in ONE fresh process, UNTIMED (peak RSS, not speed). Run by run.sh only.
load: create the narrow table T(id INTEGER, grp INTEGER, val DOUBLE, cat STRING) with N rows (the rows of result-transport's `narrow`), close, print CHECK load.
read: open the database, query `SELECT id, grp, val, cat FROM T`, read it through PATH, print exactly one RESULT line:
  base_rss_mib (VmRSS after open + one tiny query + gc, before the read), peak_hwm_mib (VmHWM after clear_refs, at the end of the read, results still referenced),
  delta_mib = peak - base, tm_peak_mib (tracemalloc peak of the read, only in `tm` mode: tracemalloc slows the read, so it is a separate process), anon_mib (RssAnon at the end), wall_s (info only),
  data_mib (the stored payload of the N rows: 8 + 8 + 8 + len(cat) bytes each; the unit of the drop rule).
PATH: ijb (iter_json_batches, batch 10000) | ijb1k (batch 1000) | to_json_list | to_list | iter_dicts (streams, nothing kept) | to_columns | to_arrow | to_polars | to_dataframe
Output contract: ENV, RESULT, CHECK <name> ok=1|0, DONE (read by run.sh and score.py). CHECK read.<path>: row count == N and sum(id) == N(N-1)/2 and sum(len(cat)) as generated.
"""
import gc
import json
import os
import platform
import sys
import time

MODE = sys.argv[1]
DB = sys.argv[2]
N = int(sys.argv[3]) if MODE == "load" else int(sys.argv[4])
SLICE = 50_000
GROUPS = 1000


def vm(key):
    for line in open("/proc/self/status"):
        if line.startswith(key + ":"):
            return int(line.split()[1]) / 1024.0
    return 0.0


def reset_hwm():
    with open("/proc/self/clear_refs", "w") as f:
        f.write("5")
    return abs(vm("VmHWM") - vm("VmRSS")) < 2.0  # after the reset the peak is the current size


def gen_cat(i):
    return f"c{i % 20}"


def expected():
    ids = N * (N - 1) // 2
    cat_len = sum(len(gen_cat(i)) for i in range(N))
    return ids, cat_len


def rows(lo, hi):
    return [{"id": i, "grp": i % GROUPS, "val": ((i * 37) % 10007) / 7.0, "cat": gen_cat(i)} for i in range(lo, hi)]


def env_line(arcadedb):
    import importlib.metadata as md

    dist, ver = "?", "?"
    for d in ("arcadedb", "arcadedb-jvm"):
        try:
            ver, dist = md.version(d), d
            break
        except md.PackageNotFoundError:
            continue
    print(
        f"ENV mode={MODE} backend={arcadedb.__backend__} dist={dist} version={ver} python={platform.python_version()} "
        f"isolate_args={os.environ.get('ARCADEDB_NATIVE_ISOLATE_ARGS', '')!r} jvm_args={os.environ.get('ARCADEDB_JVM_ARGS', '')!r} "
        f"cpus={sorted(os.sched_getaffinity(0))} rows={N}",
        flush=True,
    )


import arcadedb  # noqa: E402

env_line(arcadedb)
bad = []

if MODE == "load":
    db = arcadedb.create_database(DB)
    db.command("sql", "CREATE DOCUMENT TYPE T")
    for p, t in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING")):
        db.command("sql", f"CREATE PROPERTY T.{p} {t}")
    for lo in range(0, N, SLICE):
        db.insert_many("T", rows(lo, min(N, lo + SLICE)))
    got = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
    db.close()
    ok = got == N
    print(f"CHECK load ok={int(ok)} rows={got} want={N}", flush=True)
    print(f"DONE failed={0 if ok else 1}", flush=True)
    sys.exit(0 if ok else 1)

PATH = sys.argv[3]
TM = len(sys.argv) > 5 and sys.argv[5] == "tm"
Q = "SELECT id, grp, val, cat FROM T"
want_ids, want_cat = expected()
data_mib = (N * 24 + want_cat) / 1048576.0


def sums_rows(batch, acc):
    for r in batch:
        acc[0] += 1
        acc[1] += r["id"]
        acc[2] += len(r["cat"])


def run(rs):
    """Read rs through PATH; return (keep, acc) with acc = [rows, sum id, sum len cat]; keep holds what the path returns (a streaming path keeps nothing)."""
    acc = [0, 0, 0]
    if PATH in ("ijb", "ijb1k"):
        for batch in rs.iter_json_batches(batch_size=10_000 if PATH == "ijb" else 1_000):
            sums_rows(batch, acc)
        return None, acc
    if PATH == "iter_dicts":
        for r in rs.iter_dicts():
            acc[0] += 1
            acc[1] += r["id"]
            acc[2] += len(r["cat"])
        return None, acc
    if PATH in ("to_json_list", "to_list"):
        out = rs.to_json_list() if PATH == "to_json_list" else rs.to_list()
        sums_rows(out, acc)
        return out, acc
    if PATH == "to_columns":
        c = rs.to_columns()
        acc[0], acc[1], acc[2] = len(c["id"]), int(c["id"].sum()), sum(len(s) for s in c["cat"])
        return c, acc
    if PATH == "to_arrow":
        import pyarrow.compute as pc

        t = rs.to_arrow()
        acc[0], acc[1], acc[2] = t.num_rows, int(pc.sum(t["id"]).as_py()), int(pc.sum(pc.utf8_length(t["cat"])).as_py())
        return t, acc
    if PATH == "to_polars":
        t = rs.to_polars()
        acc[0], acc[1], acc[2] = t.height, int(t["id"].sum()), int(t["cat"].str.len_chars().sum())
        return t, acc
    if PATH == "to_dataframe":
        t = rs.to_dataframe()
        acc[0], acc[1], acc[2] = len(t), int(t["id"].sum()), int(t["cat"].str.len().sum())
        return t, acc
    raise SystemExit(f"unknown PATH {PATH}")


db = arcadedb.open_database(DB)
db.query("sql", Q + " LIMIT 1").to_list()  # warm the statement path and the library before the baseline
gc.collect()
hwm_ok = reset_hwm()
base = vm("VmRSS")
if TM:
    import tracemalloc

    tracemalloc.start()
t0 = time.perf_counter()
keep, acc = run(db.query("sql", Q))
wall = time.perf_counter() - t0
tm_peak = None
if TM:
    tm_peak = tracemalloc.get_traced_memory()[1] / 1048576.0
    tracemalloc.stop()
peak = vm("VmHWM")
anon = vm("RssAnon")
keep = None
ok = acc[0] == N and acc[1] == want_ids and acc[2] == want_cat
if not ok:
    bad.append(f"rows={acc[0]} sum_id={acc[1]} sum_len_cat={acc[2]} want {N} {want_ids} {want_cat}")
res = {
    "path": PATH,
    "backend": arcadedb.__backend__,
    "tm": int(TM),
    "rows": acc[0],
    "base_rss_mib": round(base, 1),
    "peak_hwm_mib": round(peak, 1),
    "delta_mib": round(peak - base, 1),
    "tm_peak_mib": None if tm_peak is None else round(tm_peak, 1),
    "anon_mib": round(anon, 1),
    "wall_s": round(wall, 3),
    "data_mib": round(data_mib, 2),
    "hwm_reset_ok": int(hwm_ok),
}
print("RESULT " + json.dumps(res), flush=True)
print(f"CHECK read.{PATH} ok={int(ok)} {'; '.join(bad)}", flush=True)
print(f"DONE failed={len(bad)}", flush=True)
db.close()
sys.exit(0 if ok else 1)

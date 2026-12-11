"""One repetition of one e2 cell, with the page-cache state of the engine's own files recorded around it (humemai/mmdbbench#273).

Run by run_ab.sh inside `uv run --no-project --with <the arm's packages>`; argv: ARM COND BLOCK REP EVICT(0|1) OUTDIR CHECKOUT.
It puts `<CHECKOUT>/experiments` on sys.path, optionally evicts the files of the installed distributions of the arm from the page cache
(`pagecache.evict`, which raises if a page survives), records how much of them is resident before the eviction, after it and after the run,
then runs `e2_hybrid.py --backend ARM --workload hybrid --scale $KIT_SCALE` in this process and writes `rep_<block>_<cond>_<rep>.json` with the
figures of the row, the settings of the process and the host, and the residency. Nothing here changes what the cell does.
"""
import importlib.metadata as md
import json
import os
import runpy
import sys
import time

ARM, COND, BLOCK, REP, EVICT, OUTDIR, CHECKOUT = sys.argv[1:8]
sys.path.insert(0, os.path.join(CHECKOUT, "experiments"))
import pagecache  # noqa: E402

DISTS = {"arcadedb_e2": ["arcadedb-jvm", "numpy"], "duckdb_e2": ["duckdb", "numpy", "pyarrow"], "arcadedb_e2_server": []}
METRICS = ("retrieval_p50_ms", "warm_retrieval_p50_ms", "filtered_p50_ms", "warm_filtered_p50_ms", "hybrid_p50_ms")


def roots():
    """The top-level directories and files of the installed distributions of the arm, under site-packages."""
    out = set()
    for name in DISTS[ARM]:
        d = md.distribution(name)
        base = str(d.locate_file(""))
        for f in d.files or []:
            top = str(f).split("/")[0]
            if not top.endswith((".dist-info", ".pth")) and top != "..":
                out.add(os.path.join(base, top))
    return sorted(p for p in out if os.path.exists(p))


def residency(paths):
    res = tot = 0
    for root in paths:
        for p in pagecache._files(root):
            try:
                r, t = pagecache.resident_pages(p)
            except OSError:
                continue
            res += r
            tot += t
    return {"resident_pages": res, "pages": tot, "fraction": round(res / tot, 4) if tot else None}


def host():
    def read(p):
        try:
            return open(p).read().strip()
        except OSError:
            return None
    cpus = sorted(os.sched_getaffinity(0))
    return {"cpus": cpus, "loadavg": os.getloadavg(), "governor": read(f"/sys/devices/system/cpu/cpu{cpus[0]}/cpufreq/scaling_governor"),
            "thp": read("/sys/kernel/mm/transparent_hugepage/enabled"), "no_turbo": read("/sys/devices/system/cpu/intel_pstate/no_turbo"),
            "mem_available_kib": next((int(x.split()[1]) for x in open("/proc/meminfo") if x.startswith("MemAvailable")), None)}


paths = roots()
rec = {"arm": ARM, "cond": COND, "block": int(BLOCK), "rep": int(REP), "evict": EVICT == "1", "t0": time.time(), "files_tracked": len(paths), "host": host(),
       "settings": {k: os.environ.get(k) for k in ("ARCADEDB_HEAP", "BENCH_DURABILITY", "BENCH_ARCADEDB_HTTP_CLIENT", "BENCH_SERVER_HOST", "BENCH_SERVER_PORT",
                                                   "JAVA_TOOL_OPTIONS", "ARCADEDB_JVM_ARGS", "E2_PRODUCTS", "BENCH_WORKDIR")}}
rec["resident_before"] = residency(paths) if paths else None
if EVICT == "1" and paths:
    for p in paths:
        pagecache.evict(p)
    rec["resident_after_evict"] = residency(paths)
out_json = os.path.join(OUTDIR, f"row_{BLOCK}_{COND}_{REP}.json")
sys.argv = ["e2_hybrid.py", "--backend", ARM, "--workload", "hybrid", "--scale", os.environ.get("KIT_SCALE", "e2"), "--out", out_json]
t = time.perf_counter()
status = 0
try:
    runpy.run_path(os.path.join(CHECKOUT, "experiments", "e2_hybrid.py"), run_name="__main__")
except SystemExit as e:
    status = e.code or 0
rec["wall_s"] = round(time.perf_counter() - t, 3)
rec["exit"] = status
rec["resident_after_run"] = residency(paths) if paths else None
if os.path.exists(out_json):
    row = json.load(open(out_json))
    rec["metrics"] = {k: row.get(k) for k in METRICS}
    rec["engine_version"] = row.get("engine_version")
    rec["jvm_args"] = row.get("jvm_args") or row.get("jvm_flags")
with open(os.path.join(OUTDIR, f"rep_{BLOCK}_{COND}_{REP}.json"), "w") as f:
    json.dump(rec, f, indent=1, default=str)
sys.exit(status)

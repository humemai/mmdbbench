"""REMOVE WHEN: the bindings A/B study (README.md here) is finished and its numbers are in the guide.
PORTED 2026-10-30 (README amendment) to the matched dev pair: the import name is `arcadedb` (native or JVM package, whichever tree the caller put on PYTHONPATH; WANT_BACKEND=native|jvm is checked
against `arcadedb.__backend__`), no jvm_kwargs: the heap is the package default (env.sh of this folder), BENCH_HEAP is gone.
Shared by ingest.py, materialize.py, udf.py, callbacks.py: argument parsing, deterministic data, JVM/db setup, RSS sampling, RESULT printing.

Conventions (as benchmarks/python-bindings/jpype_overhead): one fresh process per measurement, data generated from a seed, the answer
checked before any timing is printed, `RESULT <figure> <value> <unit>` lines on stdout. A run that prints `CHECK ok` passed its assertions;
to_jsonl.py ignores a run without it. Environment: BENCH_WORK (scratch dir, py.sh sets it per package),
BENCH_DBS (cached read-only databases, default ~/build-scratch/bindings-ab-dbs)."""
import argparse, gc, math, os, shutil, sys, tempfile, threading, time
import numpy as np

WANT = os.environ.get("WANT_BACKEND", "")
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/bindings-ab-work"))
DBS = os.environ.get("BENCH_DBS", os.path.expanduser("~/build-scratch/bindings-ab-dbs"))


def parse_arm(s):
    """`base[+declared][@bsN]` -> (base, declared, batch_size or None). `insert_dataframe_pandas+declared@bs1000`."""
    bs = None
    if "@bs" in s:
        s, b = s.split("@bs"); bs = int(b)
    declared = s.endswith("+declared")
    return (s[: -len("+declared")] if declared else s), declared, bs


def base_parser(desc):
    p = argparse.ArgumentParser(description=desc)
    p.add_argument("--arm", required=True)
    p.add_argument("--rows", type=int, required=True)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--no-warm", action="store_true", help="skip the untimed 1000-row warm-up of the arm")
    p.add_argument("--prepare", action="store_true", help="build the cached database (materialize, udf) and exit")
    return p


def info():
    import importlib
    v = []
    for m in ("arcadedb", "jpype", "numpy", "pandas", "polars", "pyarrow"):
        try: v.append(f"{m}={getattr(importlib.import_module(m), '__version__', '?')}")
        except Exception: v.append(f"{m}=none")
    print("INFO " + " ".join(v) + f" backend={arcadedb().__backend__} python={sys.version.split()[0]}", flush=True)


def result(figure, value, unit):
    print(f"RESULT {figure} {value:.9g} {unit}", flush=True)


def rss_bytes():
    try:
        import psutil
        return psutil.Process().memory_info().rss
    except ImportError:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")


class RssPeak:
    """Peak process RSS minus RSS at entry, sampled by a thread every `interval` s (equal for both arms; not used where the GIL is the subject)."""
    def __init__(self, interval=0.02): self.interval = interval
    def __enter__(self):
        self.base = self.peak = rss_bytes(); self._stop = threading.Event()
        def run():
            while not self._stop.wait(self.interval): self.peak = max(self.peak, rss_bytes())
        self._t = threading.Thread(target=run, daemon=True); self._t.start(); return self
    def __exit__(self, *a):
        self._stop.set(); self._t.join(); self.peak = max(self.peak, rss_bytes())
    @property
    def delta_mb(self): return (self.peak - self.base) / 1048576.0


# ---- data -------------------------------------------------------------------------------------------------------------------------

def gen(shape, n, seed):
    """-> (cols: dict name -> numpy array or list, declared: dict name -> SQL property type). Deterministic in (shape, n, seed); no nulls."""
    rng = np.random.default_rng(seed)
    cols = {"id": np.arange(n, dtype=np.int64)}
    dec = {"id": "LONG"}
    if shape == "numeric":
        cols["a"] = rng.integers(0, 10**9, n); cols["b"] = rng.integers(0, 1000, n)
        for k in "xyz": cols[k] = rng.random(n)
        dec.update(a="LONG", b="INTEGER", x="DOUBLE", y="DOUBLE", z="DOUBLE")
    elif shape == "mixed":
        pool = [f"cat-{i:02d}" for i in range(20)]
        cols["x"] = rng.random(n); cols["flag"] = rng.random(n) < 0.5
        cols["name"] = [f"user_{i:09d}" for i in range(n)]
        cols["category"] = [pool[i] for i in rng.integers(0, 20, n).tolist()]
        cols["qty"] = rng.integers(0, 1000, n)
        dec.update(x="DOUBLE", flag="BOOLEAN", name="STRING", category="STRING", qty="INTEGER")
    elif shape == "temporal":
        base = np.datetime64("2026-01-01T00:00:00", "us")
        for k in ("ts", "ts2"): cols[k] = base + rng.integers(0, 365 * 86400 * 10**6, n).astype("timedelta64[us]")
        cols["x"] = rng.random(n)
        dec.update(ts="DATETIME_MICROS", ts2="DATETIME_MICROS", x="DOUBLE")
    elif shape == "strings":  # string-heavy result sets (materialize)
        pool = [f"note {i:04d} " + "lorem ipsum dolor sit amet " * 2 for i in range(1000)]
        cities = [f"city-{i:02d}" for i in range(50)]
        cols["name"] = [f"user_{i:09d}" for i in range(n)]
        cols["city"] = [cities[i] for i in rng.integers(0, 50, n).tolist()]
        cols["note"] = [pool[i] for i in rng.integers(0, 1000, n).tolist()]
        cols["x"] = rng.random(n)
        dec.update(name="STRING", city="STRING", note="STRING", x="DOUBLE")
    else:
        raise SystemExit(f"unknown shape {shape}")
    return cols, dec


def rows_of(cols):
    """list of dicts with plain Python values (datetime64 -> datetime), the shape insert_many takes."""
    names = list(cols)
    lists = [c.tolist() if hasattr(c, "tolist") else c for c in cols.values()]
    return [dict(zip(names, r)) for r in zip(*lists)]


def close_to(a, b, rel=1e-6): return math.isclose(float(a), float(b), rel_tol=rel, abs_tol=1e-9)


# ---- db ---------------------------------------------------------------------------------------------------------------------------

def arcadedb():
    import arcadedb as a
    if WANT and a.__backend__ != WANT: raise SystemExit(f"WANT_BACKEND={WANT} but arcadedb runs the {a.__backend__} backend")
    return a


def fresh_db(prefix):
    os.makedirs(WORK, exist_ok=True); d = tempfile.mkdtemp(prefix=prefix + "-", dir=WORK)
    return d, arcadedb().create_database(os.path.join(d, "db"))


def open_cached_copy(key, build):
    """Copy the cached database `key` (built once by build(path)) to a private dir and open it; returns (dir, db)."""
    os.makedirs(DBS, exist_ok=True); src = os.path.join(DBS, key)
    if not os.path.exists(os.path.join(src, "DONE")):
        shutil.rmtree(src, ignore_errors=True); os.makedirs(src); build(os.path.join(src, "db")); open(os.path.join(src, "DONE"), "w").close()
    os.makedirs(WORK, exist_ok=True); d = tempfile.mkdtemp(prefix=key + "-", dir=WORK)
    shutil.copytree(os.path.join(src, "db"), os.path.join(d, "db"))
    return d, arcadedb().open_database(os.path.join(d, "db"))


def cleanup(d, db=None):
    try:
        if db is not None: db.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)

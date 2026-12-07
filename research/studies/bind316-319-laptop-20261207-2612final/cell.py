#!/usr/bin/env python3
"""cell.py UNIT ARM TREE WORK: ONE fresh process of one arm of one unit (study.py starts it, never by hand on a lane).

UNIT   d316  insert_arrow of the 10-column LineItem document table; arm A and Z: l_shipdate as a plain int32 column, arm B: as date32.
       n100  native wheel, vertex loads of 100,000 rows: g1 (insert_dataframe, 4 columns), e2 and l3d (insert_arrow with a vector).
       n1m   native wheel, insert_dataframe of 1,000,000 g1 vertices.
       j1m   JVM wheel, the same 1,000,000-row load.
Every arm runs as shipped with the default settings. The route of the load (columnar entry, per-row fallback, graph_batch) and the bytes appended to the *.wal files
are recorded per cell by an untimed probe and never decide validity.
TREE   the unzipped wheel of this arm, put first on sys.path. WORK: a fresh folder for the database.
Env: KIT_SCALE (full | smoke | dry). The data are pure functions of the row number, so every arm and round loads the same rows.
Output: one line "RESULT_JSON {...}". Untimed: data generation, schema, warm-up loads into a twin type, the route and write-ahead log
probes, the digest check, every memory reading. Timed: the insert calls only (wall and process CPU time, summed over the calls).
"""
import collections
import gc
import hashlib
import json
import math
import os
import sys
import time

SCALE = {
    "full": {"li": dict(calls=4, rows=122_880, warm=1, probe=5_000), "g1": dict(calls=20, rows=5_000, warm=4),
             "e2": dict(calls=2, rows=50_000, warm=1), "l3d": dict(calls=10, rows=10_000, warm=2),
             "m1": dict(calls=1, rows=1_000_000, warm=1, warm_rows=100_000)},
    "smoke": {"li": dict(calls=2, rows=5_000, warm=1, probe=500), "g1": dict(calls=2, rows=1_000, warm=1),
              "e2": dict(calls=2, rows=1_000, warm=1), "l3d": dict(calls=2, rows=1_000, warm=1),
              "m1": dict(calls=1, rows=1_000_000, warm=1, warm_rows=100_000)},   # the full size: the rehearsal shows that 1,000,000 rows fit the heap
    "dry": {"li": dict(calls=2, rows=5_000, warm=1, probe=500), "g1": dict(calls=2, rows=1_000, warm=1),
              "e2": dict(calls=2, rows=1_000, warm=1), "l3d": dict(calls=2, rows=1_000, warm=1),
              "m1": dict(calls=1, rows=20_000, warm=1, warm_rows=2_000)},   # the dry run with the stand-in package (KIT_DRYRUN=1)
}
FIGS = {"d316": ("li",), "n100": ("g1", "e2", "l3d"), "n1m": ("m1",), "j1m": ("m1",)}
BACKEND = {"d316": "native", "n100": "native", "n1m": "native", "j1m": "jvm"}
DIM = {"e2": 64, "l3d": 96}
MUL = {"e2": 131, "l3d": 257}
TYPE = {"g1": "Person", "e2": "Product", "l3d": "Article", "m1": "Person"}
PROBE_ROWS = 500
LI_NUM = ("l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount", "l_tax")
LI_STR = ("l_returnflag", "l_linestatus", "l_shipmode")
LI_ORDER = ("l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount", "l_tax",
            "l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode")
LI_SQL = {"l_orderkey": "LONG", "l_partkey": "LONG", "l_quantity": "DOUBLE", "l_extendedprice": "DOUBLE", "l_discount": "DOUBLE",
          "l_tax": "DOUBLE", "l_returnflag": "STRING", "l_linestatus": "STRING", "l_shipmode": "STRING"}
PC = time.perf_counter


# ---------------------------------------------------------------- data: pure functions of the row number
def li_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    rf, ls = ("A", "N", "R"), ("O", "F")
    sm = ("AIR", "FOB", "MAIL", "RAIL", "REG AIR", "SHIP", "TRUCK")
    y = (1992 + (r * 13) % 7).tolist()
    m = (1 + (r * 7) % 12).tolist()
    d = (1 + (r * 3) % 28).tolist()
    days = np.array([f"{a}-{b:02d}-{c:02d}" for a, b, c in zip(y, m, d)], dtype="datetime64[D]").astype(np.int64).astype(np.int32)
    return {
        "l_orderkey": r // 4 + 1,
        "l_partkey": (r * 7919) % 200_000 + 1,
        "l_quantity": (1 + r % 50).astype(np.float64),
        "l_extendedprice": ((r * 31) % 100_000) / 100.0 + 900.0,
        "l_discount": (r % 11) / 100.0,
        "l_tax": (r % 9) / 100.0,
        "l_returnflag": [rf[k] for k in (r % 3).tolist()],
        "l_linestatus": [ls[k] for k in (r % 2).tolist()],
        "l_shipdate": days,
        "l_shipmode": [sm[k] for k in (r % 7).tolist()],
    }


def person_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"id": r, "name": [f"person_{k}" for k in r.tolist()], "age": 18 + (r * 37) % 73, "city": [f"city_{k}" for k in ((r * 11) % 50).tolist()]}


def vec_matrix(np, start, n, dim, mul):
    r = np.arange(start, start + n, dtype=np.int64)
    j = np.arange(dim, dtype=np.int64)
    return (((r[:, None] * mul + j[None, :] * 17) % 1000).astype(np.float32)) / np.float32(1000.0)


def to_py(col):
    return col.tolist() if hasattr(col, "tolist") else list(col)


# ---------------------------------------------------------------- what the stored data must be
class Expect:
    """Accumulated from the generators, never from the database."""

    def __init__(self, sums, groups):
        self.n = 0
        self.s = {c: 0.0 for c in sums}
        self.g = {c: collections.Counter() for c in groups}

    def add(self, np, cols, n):
        self.n += n
        for c in self.s:
            self.s[c] += float(np.sum(np.asarray(cols[c], dtype=np.float64)))
        for c in self.g:
            self.g[c].update(str(v) for v in to_py(cols[c]))


def db_digest(db, tname, exp, key_of=None):
    key_of = key_of or {}
    bad = []
    got_n = int(db.query("sql", f"SELECT count(*) AS n FROM {tname}").to_list()[0]["n"])
    if got_n != exp.n:
        bad.append(f"count {got_n} != {exp.n}")
    parts = [f"n={got_n}"]
    if exp.s:
        cols = list(exp.s)
        row = db.query("sql", "SELECT " + ", ".join(f"sum({c}) AS s{i}" for i, c in enumerate(cols)) + f" FROM {tname}").to_list()[0]
        for i, c in enumerate(cols):
            got = row[f"s{i}"]
            if got is None or not math.isclose(float(got), exp.s[c], rel_tol=1e-7, abs_tol=1e-6):
                bad.append(f"sum({c}) {got} != {exp.s[c]}")
            parts.append(f"s:{c}={'%.6g' % float(got or 0)}")
    for c, want in exp.g.items():
        norm = key_of.get(c, str)
        got = collections.Counter()
        for r in db.query("sql", f"SELECT {c} AS k, count(*) AS n FROM {tname} GROUP BY {c}").to_list():
            got[norm(r["k"])] += int(r["n"])
        if got != want:
            bad.append(f"group counts of {c} differ")
        parts.append(f"g:{c}=" + hashlib.sha256(json.dumps(sorted(got.items())).encode()).hexdigest()[:16])
    return bad, ";".join(parts)


# ---------------------------------------------------------------- process counters
def proc_status_mib(key):
    for line in open("/proc/self/status"):
        if line.startswith(key + ":"):
            return int(line.split()[1]) / 1024.0
    return -1.0


def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


def throttle_ms(cpus):
    total = 0
    for cpu in cpus:
        try:
            with open(f"/sys/devices/system/cpu/cpu{cpu}/thermal_throttle/core_throttle_total_time_ms") as f:
                total += int(f.read())
        except (OSError, ValueError):
            return None
    return total


def wal_sizes(folder):
    out = {}
    for root, _, files in os.walk(folder):
        for name in files:
            if name.endswith(".wal"):
                try:
                    out[os.path.join(root, name)] = os.path.getsize(os.path.join(root, name))
                except OSError:
                    pass
    return out


def wal_growth(before, after):
    """Bytes appended to the database's write-ahead log files between two readings."""
    return sum(max(0, size - before.get(path, 0)) for path, size in after.items())


class Timed:
    """The measured phase of one figure: add() times one call; done() returns the record."""

    def __init__(self):
        gc.collect()
        self.hwm_reset = reset_hwm()
        self.cpus = sorted(os.sched_getaffinity(0))
        self.wall = self.cpu = 0.0
        self.th0 = self.t0 = None

    def add(self, fn):
        if self.t0 is None:
            self.th0 = throttle_ms(self.cpus)
            self.t0 = time.time()
        c0, p0 = time.process_time(), PC()
        result = fn()
        p1, c1 = PC(), time.process_time()
        self.wall += p1 - p0
        self.cpu += c1 - c0
        self.t1 = time.time()
        return result

    def done(self, rows):
        th1 = throttle_ms(self.cpus)
        return {"wall_s": self.wall, "cpu_s": self.cpu, "rows": rows, "t0": self.t0, "t1": self.t1,
                "throttle_ms": None if self.th0 is None or th1 is None else th1 - self.th0, "ncores": len(self.cpus),
                "hwm_mib": proc_status_mib("VmHWM"), "anon_mib": proc_status_mib("RssAnon"), "hwm_reset": self.hwm_reset}


class Spy:
    """Counts the calls of the load routes (the arguments of graph_batch are recorded as they are, nothing is added)."""

    def __init__(self, db_class):
        self.reset()
        spy = self
        self._graph_batch = getattr(db_class, "graph_batch", None)
        if self._graph_batch is not None:
            orig_gb = self._graph_batch

            def graph_batch(db, *args, **kwargs):
                spy.gb.append({k: str(v) for k, v in kwargs.items()})
                return orig_gb(db, *args, **kwargs)
            db_class.graph_batch = graph_batch

    def watch_columns(self, db_class, backend):
        """Wrap the columnar entry of this wheel for the untimed probe only; call restore() after it."""
        self._restore = []
        spy = self
        if backend == "native":
            try:
                import arcadedb._native.bulk as bulk
            except ImportError:
                return
            orig = getattr(bulk, "insert_columns_fast", None)
            if orig is None:
                return

            def insert_columns_fast(*args, **kwargs):
                got = orig(*args, **kwargs)
                spy.columnar += got is not None
                spy.fallback += got is None
                return got
            bulk.insert_columns_fast = insert_columns_fast
            self._restore.append((bulk, "insert_columns_fast", orig))
        else:
            orig = getattr(db_class, "insert_columns", None)
            if orig is None:
                return

            def insert_columns(db, *args, **kwargs):
                spy.columnar += 1
                return orig(db, *args, **kwargs)
            db_class.insert_columns = insert_columns
            self._restore.append((db_class, "insert_columns", orig))

    def restore(self):
        for obj, name, orig in getattr(self, "_restore", []):
            setattr(obj, name, orig)
        self._restore = []

    def reset(self):
        self.gb, self.columnar, self.fallback = [], 0, 0

    def route(self):
        label = "columnar" if self.columnar and not self.fallback else "fallback" if self.fallback else "graph_batch" if self.gb else "none"
        return {"label": label, "graph_batch_calls": len(self.gb), "graph_batch_kwargs": self.gb[:4], "columnar_calls": self.columnar, "columnar_fallbacks": self.fallback}


# ---------------------------------------------------------------- the two kinds of figure
def run_li(a, np, pa, db, arm, spec, backend, spy):
    rows, calls, warm = spec["rows"], spec["calls"], spec["warm"]
    variant = "date" if arm == "B" else "num"
    writers = int(db.async_executor().get_parallel_level())
    sqlt = dict(LI_SQL, l_shipdate="DATE" if variant == "date" else "INTEGER")
    for t in ("LineItem", "LineItemW", "LineItemP"):
        db.command("sql", f"CREATE DOCUMENT TYPE {t} BUCKETS {writers}")
        for c in LI_ORDER:
            db.command("sql", f"CREATE PROPERTY {t}.{c} {sqlt[c]}")

    def table(cols):
        arrays = []
        for c in LI_ORDER:
            if c == "l_shipdate":
                col = pa.array(cols[c], type=pa.int32())
                arrays.append(col.cast(pa.date32()) if variant == "date" else col)
            else:
                arrays.append(pa.array(cols[c]))
        return pa.table(arrays, names=list(LI_ORDER))

    probe = table(li_columns(np, 2 * 10 ** 9, spec["probe"]))
    spy.reset()
    spy.watch_columns(type(db), backend)
    try:
        db.insert_arrow("LineItemP", probe, batch_size=rows)
    finally:
        spy.restore()
    route = spy.route()
    route["column_type"] = str(probe.schema.field("l_shipdate").type)
    for k in range(warm):
        if db.insert_arrow("LineItemW", table(li_columns(np, 10 ** 9 + k * rows, rows)), batch_size=rows) != rows:
            raise RuntimeError("warm-up insert returned another row count")

    epoch = np.datetime64("1970-01-01", "D")
    day_key = (lambda v: str(v)[:10]) if variant == "date" else (lambda v: str(int(v)))
    exp = Expect(list(LI_NUM) + ([] if variant == "date" else ["l_shipdate"]), list(LI_STR) + ["l_shipdate"])
    timed = Timed()
    for k in range(calls):
        cols = li_columns(np, k * rows, rows)
        payload = table(cols)
        n = timed.add(lambda: db.insert_arrow("LineItem", payload, batch_size=rows))
        if n != rows:
            raise RuntimeError(f"insert returned {n}, wanted {rows}")
        want = dict(cols)
        if variant == "date":
            want["l_shipdate"] = [str(v) for v in (epoch + cols["l_shipdate"].astype("timedelta64[D]"))]
        exp.add(np, want, rows)
    rec = timed.done(rows * calls)
    rec["digest_bad"], rec["digest"] = db_digest(db, "LineItem", exp, {"l_shipdate": day_key})
    rec["route"] = route
    return rec


def run_vertex(a, np, pa, pd, db, dbpath, fig, spec, backend, spy):
    shape = "g1" if fig == "m1" else fig
    rows, calls, warm = spec["rows"], spec["calls"], spec["warm"]
    warm_rows = spec.get("warm_rows", rows)
    base = TYPE[fig]
    types = {k: base + suffix for k, suffix in (("main", ""), ("warm", "W"), ("probe", "P"))}
    for t in types.values():
        db.command("sql", f"CREATE VERTEX TYPE {t}")
        if shape == "g1":
            for c, kind in (("id", "LONG"), ("name", "STRING"), ("age", "INTEGER"), ("city", "STRING")):
                db.command("sql", f"CREATE PROPERTY {t}.{c} {kind}")
            db.command("sql", f"CREATE INDEX ON {t} (id) UNIQUE")
        else:
            key = "pid" if shape == "e2" else "vid"
            db.command("sql", f"CREATE PROPERTY {t}.{key} {'LONG' if shape == 'e2' else 'INTEGER'}")   # pid is LONG: the probe starts at 2e9 and the old kit's INTEGER refused values past 2^31 (a fault of the first kit)
            if shape == "e2":
                db.command("sql", f"CREATE PROPERTY {t}.views INTEGER")
            db.command("sql", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")

    def make(start, n):
        if shape == "g1":
            return person_columns(np, start, n), None
        r = np.arange(start, start + n, dtype=np.int64)
        cols = {"pid": r, "views": r % 7} if shape == "e2" else {"vid": r}
        return cols, vec_matrix(np, start, n, DIM[shape], MUL[shape])

    def payload(cols, mat):
        if shape == "g1":
            return pd.DataFrame(cols)
        d = {k: pa.array(v) for k, v in cols.items()}
        d["embedding"] = pa.FixedSizeListArray.from_arrays(pa.array(mat.reshape(-1), type=pa.float32()), DIM[shape])
        return pa.table(d)

    def load(t, pl):
        return db.insert_dataframe(t, pl) if shape == "g1" else db.insert_arrow(t, pl)

    # the probes: which route the load takes, and whether it writes the write-ahead log (bytes appended to the *.wal files)
    probe = payload(*make(2 * 10 ** 9, PROBE_ROWS))
    spy.reset()
    spy.watch_columns(type(db), backend)
    try:
        before = wal_sizes(dbpath)
        load(types["probe"], probe)
        after = wal_sizes(dbpath)
    finally:
        spy.restore()
    route = spy.route()
    wal = {"bytes": wal_growth(before, after), "wal_files": len(after)}
    for k in range(warm):
        if load(types["warm"], payload(*make(10 ** 9 + k * warm_rows, warm_rows))) != warm_rows:
            raise RuntimeError("warm-up insert returned another row count")

    if fig == "m1":
        exp = Expect(["id", "age"], ["city"])
    elif shape == "g1":
        exp = Expect(["id", "age"], ["name", "city"])
    elif shape == "e2":
        exp = Expect(["pid", "views"], [])
    else:
        exp = Expect(["vid"], [])
    spot = []
    spy.reset()
    timed = Timed()
    for k in range(calls):
        start = k * rows
        cols, mat = make(start, rows)
        pl = payload(cols, mat)
        n = timed.add(lambda: load(types["main"], pl))
        if n != rows:
            raise RuntimeError(f"insert returned {n}, wanted {rows}")
        exp.add(np, cols, rows)
        if mat is not None:
            for j in (0, rows // 2, rows - 1):
                spot.append(("pid" if shape == "e2" else "vid", start + j, "embedding", [float(x) for x in mat[j]]))
        elif fig == "m1":
            for j in (0, 1, rows // 3, rows // 2, rows - 1):
                spot.append(("id", start + j, "name", f"person_{start + j}"))
    rec = timed.done(rows * calls)
    route["timed_graph_batch_calls"] = len(spy.gb)
    rec["digest_bad"], text = db_digest(db, types["main"], exp)
    for key, value, prop, want in spot:
        got = db.query("sql", f"SELECT {prop} AS v FROM {types['main']} WHERE {key} = {value}").to_list()
        if len(got) != 1:
            rec["digest_bad"].append(f"spot {key}={value}: {len(got)} rows")
        elif isinstance(want, list):
            have = [float(x) for x in got[0]["v"]]
            if len(have) != len(want) or any(abs(x - y) > 1e-6 for x, y in zip(have, want)):
                rec["digest_bad"].append(f"spot {key}={value}: the vector differs")
        elif got[0]["v"] != want:
            rec["digest_bad"].append(f"spot {key}={value}: {got[0]['v']!r} != {want!r}")
    rec["digest"] = text + f";spot={len(spot)}"
    rec["route"] = route
    rec["wal"] = wal
    return rec


def main():
    unit, arm, tree, work = sys.argv[1:5]
    tree = os.path.abspath(tree)
    scale = os.environ.get("KIT_SCALE", "full")
    out = {"ok": False, "unit": unit, "arm": arm, "figs": {}}
    db = None
    try:
        sys.path.insert(0, tree)
        import numpy as np
        import pandas as pd
        import pyarrow as pa

        import arcadedb as a

        backend = BACKEND[unit]
        dbpath = os.path.join(work, "db")
        db = a.create_database(dbpath)
        try:
            engine = str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"])
        except Exception as e:  # noqa: BLE001 - recorded
            engine = "unread " + type(e).__name__
        out["identity"] = {
            "backend": a.__backend__, "version": a.__version__, "engine": engine,
            "engine_constant": str(getattr(a, "ENGINE_VERSION", "")), "source_commit": str(getattr(a, "SOURCE_COMMIT", "")),
            "from_tree": os.path.abspath(a.__file__).startswith(tree + os.sep), "cpus": sorted(os.sched_getaffinity(0)),
            "python": sys.version.split()[0], "numpy": np.__version__, "pyarrow": pa.__version__, "pandas": pd.__version__,
            "isolate_args": os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""), "jvm_args": os.environ.get("ARCADEDB_JVM_ARGS", ""),
        }
        if a.__backend__ != backend or not out["identity"]["from_tree"]:
            raise RuntimeError(f"arm identity: backend {a.__backend__} (wanted {backend}) from {a.__file__} (wanted under {tree})")
        spy = Spy(type(db))
        for fig in FIGS[unit]:
            spec = SCALE[scale][fig]
            if unit == "d316":
                out["figs"][fig] = run_li(a, np, pa, db, arm, spec, backend, spy)
            else:
                out["figs"][fig] = run_vertex(a, np, pa, pd, db, dbpath, fig, spec, backend, spy)
        out["ok"] = True
    except BaseException as e:  # noqa: BLE001 - every failure is a recorded finding
        import traceback
        out["error"] = f"{type(e).__name__}: {e}"[:600]
        traceback.print_exc()
    print("RESULT_JSON " + json.dumps(out), flush=True)
    if db is not None:
        try:
            db.close()
        except Exception as e:  # noqa: BLE001 - after the result line
            print(f"close failed: {type(e).__name__}: {e}", file=sys.stderr)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()

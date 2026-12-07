#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/bindings-write-path-audit-20261109.md.
profile.py: ONE fresh process = ONE cell of the bindings INGEST profile. UNTIMED PROFILE: the seconds it prints are phase shares for a decision rule, not a speed claim.
usage: python -I profile.py --tree DIR --wheel native|jvm --shape li|part|g1|e2|l3d --variant V --db NEWDIR --rep R --out FILE.json [--smoke]
       python -I profile.py --selfcheck        (pure functions only: data generators, expected digests, phase accounting; no wheel, no database)
Shapes (the DATA SHAPE and the CALL of the paper campaign's loaders; the data is a pure function of the row number, no download):
  li    l1tpc LineItem: 10 columns (2 long, 4 double, 4 str as object arrays), 122,880 rows per call, db.insert_columns("LineItem", cols, parallel=True) (l1_tpc.py:1160-1163)
  part  l1tpc Part: row dicts {p_partkey int, p_retailprice float, stock int}, 10,000 rows per call, db.insert_many("Part", rows, commit_every=10000) (l1_tpc.py:1190-1193)
  g1    l2 Person: row dicts {id int, name str, age int, city str}, 5,000 per create_vertices call inside one db.graph_batch(use_wal=True, expected_edge_count=...) (l2_graph.py:250-259)
  e2    e2 Product: ONE create_vertices call of 50,000 rows {pid, views, embedding = a.to_java_float_array(64 floats)} in graph_batch(batch_size=5000, bidirectional=True, commit_every=5000, use_wal=True) (e2_hybrid.py:282-303)
  l3d   l3d Article: 10,000 rows per create_vertices call {vid, embedding = a.to_java_float_array(96 floats)} in one graph_batch(batch_size=10000, commit_every=10000, use_wal=True) (l3d_dense.py:671-676)
Variants (README.md says what each one isolates): li native ic_par ic_seq im_seq im_par; li jvm ic_par ic_seq ic_num ic_str im_seq im_par;
  part, g1, e2, l3d: native lane variant only (im or cv); jvm lane variant plus the noval twin (im_noval or cv_noval: the per-row validation removed).
Phases (exclusive, innermost wins; a window is one call of the loader as the lane makes it): caller (the lane's own row building, kept inside the window), prep (Python work inside the wheel before the foreign call: column packing,
column-to-row conversion, JSON text, JPype column conversion, vector split), validate (json_bulk_dumps_tagged, bulk_row_ok), boundary (foreign calls: native lib.call*, JVM DocumentBatcher and VertexBatcher methods), commit (begin, commit, rollback),
rest (the remaining Python of the window; on the JVM parallel paths also the wait for the writers, which is not wrapped). Python cyclic GC through gc.callbacks, per window. Memory from the cgroup files inside the cell (memory.current, anon and file of memory.stat), not the process high-water mark.
Every cell: fresh database, schema, one untimed warm-up load of the same shape into a twin type (dropped from every number), then the measured windows, then the equality check of what was stored (count, sums, group counts, vector spot reads) against the pure-function expectation."""
import argparse
import collections
import gc
import hashlib
import json
import math
import os
import statistics
import sys
import time

sys.dont_write_bytecode = True   # the wheel tree is a pinned input of another study: never write .pyc into it
PC = time.perf_counter
CATS = ("caller", "prep", "validate", "boundary", "commit", "rest")
SHAPES = ("li", "part", "g1", "e2", "l3d")
WHEELS = ("native", "jvm")
VARIANTS = {
    "li": {"native": ("ic_par", "ic_seq", "im_seq", "im_par"), "jvm": ("ic_par", "ic_seq", "ic_num", "ic_str", "im_seq", "im_par")},
    "part": {"native": ("im",), "jvm": ("im", "im_noval")},
    "g1": {"native": ("cv",), "jvm": ("cv", "cv_noval")},
    "e2": {"native": ("cv",), "jvm": ("cv", "cv_noval")},
    "l3d": {"native": ("cv",), "jvm": ("cv", "cv_noval")},
}
SCALE = {
    "full": {"li": dict(calls=4, rows=122_880, warm=1), "part": dict(calls=20, rows=10_000, warm=3), "g1": dict(calls=20, rows=5_000, warm=4),
             "e2": dict(calls=2, rows=50_000, warm=1), "l3d": dict(calls=10, rows=10_000, warm=2), "probe_reps": 15, "probe_rows": 10_000},
    "smoke": {"li": dict(calls=2, rows=5_000, warm=1), "part": dict(calls=2, rows=5_000, warm=1), "g1": dict(calls=4, rows=2_500, warm=1),
              "e2": dict(calls=2, rows=5_000, warm=1), "l3d": dict(calls=4, rows=2_500, warm=1), "probe_reps": 3, "probe_rows": 2_000},
}
DIM_E2, DIM_L3D = 64, 96
LI_NUM = ("l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount", "l_tax")
LI_STR = ("l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode")
LI_SQL = {"l_orderkey": "LONG", "l_partkey": "LONG", "l_quantity": "DOUBLE", "l_extendedprice": "DOUBLE", "l_discount": "DOUBLE", "l_tax": "DOUBLE",
          "l_returnflag": "STRING", "l_linestatus": "STRING", "l_shipdate": "STRING", "l_shipmode": "STRING"}
PART_COLS = ("p_partkey", "p_retailprice", "stock")
PERSON_COLS = ("id", "name", "age", "city")
LANE = {"li": "ic_par", "part": "im", "g1": "cv", "e2": "cv", "l3d": "cv"}


# ---------------------------------------------------------------- data: pure functions of the row number (numpy imported lazily so --selfcheck needs only numpy)
def li_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    rf, ls = ("A", "N", "R"), ("O", "F")
    sm = ("AIR", "FOB", "MAIL", "RAIL", "REG AIR", "SHIP", "TRUCK")
    y = (1992 + (r * 13) % 7).tolist()
    m = (1 + (r * 7) % 12).tolist()
    d = (1 + (r * 3) % 28).tolist()
    return {
        "l_orderkey": r // 4 + 1,
        "l_partkey": (r * 7919) % 200_000 + 1,
        "l_quantity": (1 + r % 50).astype(np.float64),
        "l_extendedprice": ((r * 31) % 100_000) / 100.0 + 900.0,
        "l_discount": (r % 11) / 100.0,
        "l_tax": (r % 9) / 100.0,
        "l_returnflag": np.array([rf[k] for k in (r % 3).tolist()], dtype=object),
        "l_linestatus": np.array([ls[k] for k in (r % 2).tolist()], dtype=object),
        "l_shipdate": np.array([f"{a}-{b:02d}-{c:02d}" for a, b, c in zip(y, m, d)], dtype=object),
        "l_shipmode": np.array([sm[k] for k in (r % 7).tolist()], dtype=object),
    }


def part_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"p_partkey": r, "p_retailprice": 900.0 + (r % 2000) / 10.0, "stock": np.full(n, 100, dtype=np.int64)}


def person_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"id": r, "name": [f"person_{k}" for k in r.tolist()], "age": 18 + (r * 37) % 73, "city": [f"city_{k}" for k in ((r * 11) % 50).tolist()]}


def vec_matrix(np, start, n, dim, mul):
    r = np.arange(start, start + n, dtype=np.int64)
    j = np.arange(dim, dtype=np.int64)
    return (((r[:, None] * mul + j[None, :] * 17) % 1000).astype(np.float32)) / np.float32(1000.0)


def product_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"pid": r, "views": r % 7}


def article_columns(np, start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    return {"vid": r}


def to_py(col):
    return col.tolist() if hasattr(col, "tolist") else list(col)


def rows_of(cols, names):
    """One dict per row with plain Python values: the shape every row-list loader hands over."""
    lists = [to_py(cols[n]) for n in names]
    return [dict(zip(names, t)) for t in zip(*lists)]


class Expect:
    """What the stored table must hold, accumulated from the generators (not from the database)."""

    def __init__(self, sums, groups):
        self.n = 0
        self.s = {c: 0.0 for c in sums}
        self.g = {c: collections.Counter() for c in groups}

    def add(self, np, cols, n):
        self.n += n
        for c in self.s:
            self.s[c] += float(np.sum(np.asarray(cols[c], dtype=np.float64)))
        for c in self.g:
            self.g[c].update(to_py(cols[c]))


def fmt(x):
    return "%.6g" % float(x)


def compare(exp, got_n, got_s, got_g):
    """Returns (ok, bad list, digest text). got_s: column -> value, got_g: column -> {key: count}."""
    bad = []
    if got_n != exp.n:
        bad.append(f"count {got_n} != {exp.n}")
    for c, v in exp.s.items():
        if got_s.get(c) is None or not math.isclose(float(got_s[c]), v, rel_tol=1e-7, abs_tol=1e-6):
            bad.append(f"sum({c}) {got_s.get(c)} != {v}")
    for c, cnt in exp.g.items():
        if dict(got_g.get(c, {})) != dict(cnt):
            bad.append(f"group counts of {c} differ")
    parts = [f"n={got_n}"] + [f"s:{c}={fmt(got_s.get(c) or 0)}" for c in sorted(exp.s)]
    for c in sorted(exp.g):
        parts.append(f"g:{c}=" + hashlib.sha256(json.dumps(sorted((str(k), v) for k, v in dict(got_g.get(c, {})).items())).encode()).hexdigest()[:16])
    return (not bad), bad, ";".join(parts)


def db_digest(db, tname, exp, spot=None):
    got_n = int(db.query("sql", f"SELECT count(*) AS n FROM {tname}").to_list()[0]["n"])
    got_s = {}
    if exp.s:
        cols = list(exp.s)
        row = db.query("sql", "SELECT " + ", ".join(f"sum({c}) AS s{i}" for i, c in enumerate(cols)) + f" FROM {tname}").to_list()[0]
        got_s = {c: row[f"s{i}"] for i, c in enumerate(cols)}
    got_g = {}
    for c in exp.g:
        got_g[c] = {r["k"]: int(r["n"]) for r in db.query("sql", f"SELECT {c} AS k, count(*) AS n FROM {tname} GROUP BY {c}").to_list()}
    ok, bad, text = compare(exp, got_n, got_s, got_g)
    if spot:
        for key, want in spot:
            rows = db.query("sql", f"SELECT embedding FROM {tname} WHERE {key[0]} = {key[1]}").to_list()
            if len(rows) != 1:
                bad.append(f"spot {key}: {len(rows)} rows")
                continue
            have = [float(x) for x in rows[0]["embedding"]]
            if len(have) != len(want) or any(abs(x - float(y)) > 1e-6 for x, y in zip(have, want)):
                bad.append(f"spot {key}: embedding differs")
        ok = not bad
        text += f";spot={len(spot)}"
    return ok, bad, text


# ---------------------------------------------------------------- phase accounting
class Acct:
    """Exclusive time per category: the innermost open category owns the time."""

    def __init__(self):
        self.stack = []
        self.mark = 0.0
        self.reset()

    def reset(self):
        self.stack = []
        self.t = {c: 0.0 for c in CATS}
        self.n = {}
        self.names = {}
        self.col = {}

    def push(self, cat):
        now = PC()
        if self.stack:
            self.t[self.stack[-1]] += now - self.mark
        self.stack.append(cat)
        self.mark = now

    def pop(self):
        now = PC()
        cat = self.stack.pop()
        self.t[cat] += now - self.mark
        self.mark = now


class Cat:
    def __init__(self, acct, cat):
        self.a, self.c = acct, cat

    def __enter__(self):
        self.a.push(self.c)

    def __exit__(self, *x):
        self.a.pop()
        return False


def selfcheck():
    import numpy as np
    A = Acct()
    A.reset()
    A.push("rest")
    time.sleep(0.02)
    with Cat(A, "prep"):
        time.sleep(0.02)
        with Cat(A, "boundary"):
            time.sleep(0.02)
        time.sleep(0.01)
    A.pop()
    tot = sum(A.t.values())
    assert 0.07 <= tot <= 0.5, tot
    assert A.t["boundary"] >= 0.019 and A.t["prep"] >= 0.029 and A.t["rest"] >= 0.019 and A.t["caller"] == 0.0, A.t
    assert abs(A.t["prep"] - 0.03) < 0.02, A.t
    # generators are pure functions of the row number: two slices agree with one
    a, b, whole = li_columns(np, 100, 50), li_columns(np, 150, 50), li_columns(np, 100, 100)
    for c in LI_NUM + LI_STR:
        assert to_py(a[c]) + to_py(b[c]) == to_py(whole[c]), c
    assert len(set(to_py(whole["l_shipdate"]))) > 20 and len(whole["l_shipdate"][0]) == 10
    assert to_py(part_columns(np, 0, 5)["p_partkey"]) == [0, 1, 2, 3, 4]
    assert person_columns(np, 7, 3)["name"] == ["person_7", "person_8", "person_9"]
    v1, v2 = vec_matrix(np, 10, 3, 64, 131), vec_matrix(np, 11, 2, 64, 131)
    assert v1.dtype == np.float32 and v1.shape == (3, 64) and np.array_equal(v1[1:], v2)
    # expectation vs digest comparison: equal passes, a changed count or group fails
    exp = Expect(["l_orderkey", "l_tax"], ["l_shipmode", "l_shipdate"])
    for s in (0, 5000):
        cols = li_columns(np, s, 5000)
        exp.add(np, cols, 5000)
    got_s = dict(exp.s)
    got_g = {c: dict(exp.g[c]) for c in exp.g}
    ok, bad, text = compare(exp, 10000, got_s, got_g)
    assert ok and not bad and text.startswith("n=10000;"), (ok, bad, text)
    got_g2 = {c: dict(v) for c, v in got_g.items()}
    k0 = next(iter(got_g2["l_shipmode"]))
    got_g2["l_shipmode"][k0] += 1
    assert not compare(exp, 10000, got_s, got_g2)[0]
    assert not compare(exp, 9999, got_s, got_g)[0]
    assert not compare(exp, 10000, dict(got_s, l_tax=got_s["l_tax"] + 1.0), got_g)[0]
    assert rows_of({"a": np.arange(3), "b": ["x", "y", "z"]}, ("a", "b")) == [{"a": 0, "b": "x"}, {"a": 1, "b": "y"}, {"a": 2, "b": "z"}]
    assert type(rows_of({"a": np.arange(2)}, ("a",))[0]["a"]) is int
    for s in SHAPES:
        assert s in LANE and LANE[s] in VARIANTS[s]["native"] and LANE[s] in VARIANTS[s]["jvm"]
    print("selfcheck ok")


# ---------------------------------------------------------------- main
def vm(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0
    return None


def cgroup_reader():
    base = None
    try:
        with open("/proc/self/cgroup") as f:
            for line in f:
                if line.startswith("0::"):
                    base = "/sys/fs/cgroup" + line[3:].strip()
        if base is None or not os.path.exists(base + "/memory.current"):
            return None, None

        def read():
            out = {"current": int(open(base + "/memory.current").read())}
            for line in open(base + "/memory.stat"):
                k, v = line.split()
                if k in ("anon", "file", "kernel", "shmem"):
                    out[k] = int(v)
            return out

        read()
        return read, base
    except (OSError, ValueError):
        return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--tree")
    ap.add_argument("--wheel", choices=WHEELS)
    ap.add_argument("--shape", choices=SHAPES)
    ap.add_argument("--variant")
    ap.add_argument("--db")
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--out")
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()
    if args.selfcheck:
        selfcheck()
        return
    for k in ("tree", "wheel", "shape", "variant", "db", "out"):
        if not getattr(args, k):
            sys.exit(f"profile.py: --{k} is required")
    if args.variant not in VARIANTS[args.shape][args.wheel]:
        sys.exit(f"profile.py: variant {args.variant} does not exist for {args.shape} on {args.wheel}: {VARIANTS[args.shape][args.wheel]}")
    sys.path.insert(0, os.path.abspath(args.tree))
    import numpy as np

    import arcadedb as a
    from arcadedb import type_conversion as T

    tree = os.path.abspath(args.tree)
    here_ok = os.path.abspath(a.__file__).startswith(tree + os.sep)
    sc = SCALE["smoke" if args.smoke else "full"]
    spec = sc[args.shape]
    rows, calls, warm = spec["rows"], spec["calls"], spec["warm"]
    var, shape, wheel = args.variant, args.shape, args.wheel
    A = Acct()
    state = {"supply": 0.0}
    gcrec = []
    gct = {}

    def gc_cb(ph, info):
        if ph == "start":
            gct["s"] = PC()
        else:
            gcrec.append((info["generation"], PC() - gct["s"]))

    gc.callbacks.append(gc_cb)
    read_cg, cg_base = cgroup_reader()

    def cg():
        return read_cg() if read_cg else None

    info = {"wheel": wheel, "shape": shape, "variant": var, "rep": args.rep, "backend": a.__backend__, "version": a.__version__, "tree_ok": here_ok,
            "python": sys.version.split()[0], "cpus": len(os.sched_getaffinity(0)), "numpy": np.__version__, "smoke": bool(args.smoke), "rows_per_call": rows, "calls": calls,
            "warm_calls": warm, "cgroup": cg_base, "gc_thresholds": list(gc.get_threshold()), "windows": [], "ok": True, "problems": [], "patched": [], "missing": [],
            "noval_applied": False, "writers": None, "probe": None, "digest": None}
    if a.__backend__ != wheel:
        info["ok"] = False
        info["problems"].append(f"backend is {a.__backend__}, not {wheel}")
    if not here_ok:
        info["ok"] = False
        info["problems"].append(f"arcadedb imported from {a.__file__}, not from {tree}")

    # ------------------------------------------------ instrumentation
    def wrap(fn, cat, key):
        def w(*x, **k):
            A.push(cat)
            try:
                return fn(*x, **k)
            finally:
                A.pop()
                A.n[key] = A.n.get(key, 0) + 1
        w.__wrapped__ = fn
        return w

    def patch(obj, name, cat, label):
        if hasattr(obj, name):
            setattr(obj, name, wrap(getattr(obj, name), cat, label + "." + name))
            info["patched"].append(f"{label}.{name}:{cat}")
        else:
            info["missing"].append(f"{label}.{name}")

    def wrap_foreign(fn, label):
        def w(*x, **k):
            nm = x[0] if x else label
            if isinstance(nm, (bytes, bytearray)):
                nm = nm.decode(errors="replace")
            nm = str(nm)
            A.push("boundary")
            try:
                return fn(*x, **k)
            finally:
                A.pop()
                A.n["boundary"] = A.n.get("boundary", 0) + 1
                A.names[nm] = A.names.get(nm, 0) + 1
        w.__wrapped__ = fn
        return w

    orig_tagged = T.json_bulk_dumps_tagged   # unpatched, for the validation probe
    if wheel == "native":
        from arcadedb._native import bulk as B
        from arcadedb._native import columnar as C
        from arcadedb._native import database as D
        from arcadedb._native import extras as E
        from arcadedb._native import lib as L
        for nm in dir(L):
            if nm.startswith("call") and callable(getattr(L, nm)):
                setattr(L, nm, wrap_foreign(getattr(L, nm), nm))
                info["patched"].append(f"lib.{nm}:boundary")
        patch(C, "rows_to_columns", "prep", "columnar")
        patch(C, "pack", "prep", "columnar")
        patch(C, "header_of", "prep", "columnar")
        patch(D, "json_bulk_dumps_tagged", "validate", "database")
        patch(D, "bulk_row_ok", "validate", "database")
        patch(B, "json_bulk_dumps_tagged", "validate", "bulk")
        patch(E, "_enc", "prep", "extras")
        patch(E, "encode_gb_args", "prep", "extras")
        for nm in ("begin", "commit", "rollback"):
            patch(D.NativeDatabase, nm, "commit", "NativeDatabase")
    else:
        import jpype

        from arcadedb import core as K
        from arcadedb import graph_batch as GB

        class JProxy:
            """The engine GraphBatch object: createVertices (the property-matrix path of create_vertices) is a boundary call; the proxy is unwrapped before it reaches a batcher."""

            def __init__(self, o):
                self._o = o

            def __getattr__(self, name):
                f = getattr(self._o, name)
                if name != "createVertices" or not callable(f):
                    return f

                def w(*x, **k):
                    A.push("boundary")
                    try:
                        return f(*x, **k)
                    finally:
                        A.pop()
                        A.n["boundary"] = A.n.get("boundary", 0) + 1
                        A.names[name] = A.names.get(name, 0) + 1
                return w

        class BatcherProxy:
            def __init__(self, cls):
                self._c = cls

            def __getattr__(self, name):
                f = getattr(self._c, name)
                if not callable(f):
                    return f

                def w(*x, **k):
                    x = tuple(v._o if type(v) is JProxy else v for v in x)
                    A.push("boundary")
                    try:
                        return f(*x, **k)
                    finally:
                        A.pop()
                        A.n["boundary"] = A.n.get("boundary", 0) + 1
                        A.names[name] = A.names.get(name, 0) + 1
                return w

        def is_batcher(nm):
            return isinstance(nm, str) and (nm.endswith(".DocumentBatcher") or nm.endswith(".VertexBatcher"))

        orig_jc = K._java_class

        def jc(name):
            c = orig_jc(name)
            return BatcherProxy(c) if is_batcher(name) else c

        K._java_class = jc

        class JpypeShim:
            def __getattr__(self, name):
                return getattr(jpype, name)

            @staticmethod
            def JClass(name, *x, **k):
                c = jpype.JClass(name, *x, **k)
                return BatcherProxy(c) if is_batcher(name) else c

        GB.jpype = JpypeShim()
        orig_gb_init = GB.GraphBatch.__init__

        def gb_init(self, *x, **k):
            orig_gb_init(self, *x, **k)
            self._java_graph_batch = JProxy(self._java_graph_batch)

        GB.GraphBatch.__init__ = gb_init
        if var.endswith("_noval"):
            if shape == "part":
                K.json_bulk_dumps_tagged = lambda rws: json.dumps(rws)
            elif shape in ("e2", "l3d"):
                GB.GraphBatch._create_vertices_json_bulk = lambda self, type_name, rows: None
            else:
                import inspect
                import textwrap
                src = textwrap.dedent(inspect.getsource(GB.GraphBatch._create_vertices_json_bulk))
                a1, a2 = "    tagged = False", "    import json\n"
                if src.count(a1) != 1 or src.count(a2) != 1 or src.index(a1) > src.index(a2):
                    sys.exit("profile.py: the validation loop anchors of GraphBatch._create_vertices_json_bulk changed: the noval variant cannot be built")
                ns = {}
                exec(compile(src[:src.index(a1)] + "    tagged = False\n\n" + src[src.index(a2):], "<noval create_vertices>", "exec"), GB.__dict__, ns)
                GB.GraphBatch._create_vertices_json_bulk = ns["_create_vertices_json_bulk"]
                GB.GraphBatch._json_bulk_ok = staticmethod(lambda rws: True)
            info["noval_applied"] = True
        patch(K, "json_bulk_dumps_tagged", "validate", "core")
        patch(GB, "json_bulk_dumps_tagged", "validate", "graph_batch")
        patch(K, "bulk_row_ok", "validate", "core")
        patch(K, "split_float_vectors", "prep", "core")
        patch(GB, "split_float_vectors", "prep", "graph_batch")
        patch(K, "declared_float_vectors", "prep", "core")
        patch(GB, "declared_float_vectors", "prep", "graph_batch")
        orig_col = K._column_to_java

        def w_col(name, values):
            A.push("prep")
            t = PC()
            try:
                return orig_col(name, values)
            finally:
                dt = PC() - t
                A.pop()
                A.col[name] = A.col.get(name, 0.0) + dt
                A.n["core._column_to_java"] = A.n.get("core._column_to_java", 0) + 1

        K._column_to_java = w_col
        info["patched"].append("core._column_to_java:prep(per column)")

    def tc(cls_obj):
        for nm in ("begin", "commit", "rollback"):
            patch(cls_obj, nm, "commit", cls_obj.__name__)

    # ------------------------------------------------ database
    db = a.create_database(args.db)
    if wheel == "jvm":
        tc(type(db))

    def ddl(*stmts):
        for s in stmts:
            db.command("sql", s)

    def window(kind, label, fn):
        g0 = len(gcrec)
        A.reset()
        t0 = PC()
        A.push("rest")
        try:
            out = fn()
        finally:
            A.pop()
        wall = PC() - t0
        mine = gcrec[g0:]
        rec = {"kind": kind, "label": label, "wall": wall, "cat": dict(A.t), "n": dict(A.n), "names": dict(A.names), "col": dict(A.col),
               "gc_n": len(mine), "gc_s": sum(x[1] for x in mine), "cg": cg(), "rss_mib": vm("VmRSS")}
        info["windows"].append(rec)
        return out


    def untimed(fn):
        t = PC()
        r = fn()
        state["supply"] += PC() - t
        return r

    def cat(c):
        return Cat(A, c)

    def vector_rows(mat, cols, names):
        """The lane's row dicts: scalar columns plus a to_java_float_array(vector) per row (built per row in Python, kept inside the window as caller work)."""
        base = rows_of(cols, names)
        for j, row in enumerate(base):
            row["embedding"] = a.to_java_float_array(mat[j])
        return base

    probe_src = {}

    # ------------------------------------------------ shape drivers: each returns (expectation, digest table name, spot list)
    def run_li():
        names = LI_NUM if var == "ic_num" else LI_STR if var == "ic_str" else LI_NUM + LI_STR
        tname = {"ic_num": "LineItemN", "ic_str": "LineItemS"}.get(var, "LineItem")
        # the lane's bucket rule (l1_tpc.py:1096-1098): one bucket per async writer; only the li cells create the executor
        try:
            info["writers"] = int(db.async_executor().get_parallel_level())
        except Exception as e:  # nosec B110 - recorded
            info["problems"].append(f"writers unknown: {e!r}")
        writers = info["writers"] or os.cpu_count() or 4
        for t in (tname, tname + "W"):
            ddl(f"CREATE DOCUMENT TYPE {t} BUCKETS {writers}", *[f"CREATE PROPERTY {t}.{c} {LI_SQL[c]}" for c in names])
        exp = Expect([c for c in names if c in LI_NUM], [c for c in names if c in LI_STR])

        def one(t, start, record):
            allc = untimed(lambda: li_columns(np, start, rows))
            cols = {c: allc[c] for c in names}

            def fn():
                if var.startswith("ic"):
                    n = db.insert_columns(t, cols, parallel=(var != "ic_seq"))
                else:
                    with cat("caller"):
                        rws = rows_of(cols, names)
                    n = db.insert_many(t, rws, parallel=(var == "im_par"))
                if n != rows:
                    raise RuntimeError(f"insert returned {n}, wanted {rows}")
                return n
            if record:
                window("call", f"call{start}", fn)
                exp.add(np, cols, rows)
            else:
                fn()
        for k in range(warm):
            one(tname + "W", 10 ** 9 + k * rows, False)
        gc.collect()
        info["cg_before"] = cg()
        for k in range(calls):
            one(tname, k * rows, True)
        n0 = min(rows, sc["probe_rows"])
        c0 = li_columns(np, 0, n0)
        probe_src.update(cols={c: c0[c] for c in names}, names=names, n=n0)
        return exp, tname, None

    def run_part():
        for t in ("Part", "PartW"):
            ddl(f"CREATE DOCUMENT TYPE {t}", f"CREATE PROPERTY {t}.p_partkey LONG")
        exp = Expect(["p_partkey", "p_retailprice", "stock"], [])

        def one(t, start, record):
            cols = untimed(lambda: part_columns(np, start, rows))

            def fn():
                with cat("caller"):
                    rws = rows_of(cols, PART_COLS)
                n = db.insert_many(t, rws, commit_every=rows)
                if n != rows:
                    raise RuntimeError(f"insert_many returned {n}, wanted {rows}")
            if record:
                window("call", f"call{start}", fn)
                exp.add(np, cols, rows)
            else:
                fn()
        for k in range(warm):
            one("PartW", 10 ** 9 + k * rows, False)
        gc.collect()
        info["cg_before"] = cg()
        for k in range(calls):
            one("Part", k * rows, True)
        c0 = part_columns(np, 0, min(rows, sc["probe_rows"]))
        probe_src.update(cols=c0, names=PART_COLS, n=len(c0["p_partkey"]))
        return exp, "Part", None

    def run_g1():
        for t in ("Person", "PersonW"):
            ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.id LONG", f"CREATE PROPERTY {t}.name STRING", f"CREATE PROPERTY {t}.age INTEGER",
                f"CREATE PROPERTY {t}.city STRING", f"CREATE INDEX ON {t} (id) UNIQUE")
        exp = Expect(["id", "age"], ["name", "city"])

        def load(t, n_chunks, base, record):
            gbc = db.graph_batch(use_wal=True, expected_edge_count=10 * rows * n_chunks)
            gb = gbc.__enter__()
            ridmap = {}
            try:
                for k in range(n_chunks):
                    start = base + k * rows
                    cols = untimed(lambda: person_columns(np, start, rows))

                    def fn():
                        with cat("caller"):
                            chunk = rows_of(cols, PERSON_COLS)
                        rids = gb.create_vertices(t, chunk)
                        with cat("caller"):
                            for p, rid in zip(chunk, rids):
                                ridmap[p["id"]] = rid
                        if len(rids) != rows:
                            raise RuntimeError(f"create_vertices returned {len(rids)} rids, wanted {rows}")
                    if record:
                        window("call", f"call{k}", fn)
                        exp.add(np, cols, rows)
                    else:
                        fn()
            finally:
                if record:
                    window("close", "close", lambda: gbc.__exit__(None, None, None))
                else:
                    gbc.__exit__(None, None, None)
        load("PersonW", warm, 10 ** 9, False)
        gc.collect()
        info["cg_before"] = cg()
        load("Person", calls, 0, True)
        c0 = person_columns(np, 0, min(rows, sc["probe_rows"]))
        probe_src.update(cols=c0, names=PERSON_COLS, n=len(c0["id"]))
        return exp, "Person", None

    def run_e2():
        for t in ("Product", "ProductW"):
            ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.pid INTEGER", f"CREATE PROPERTY {t}.views INTEGER", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
        exp = Expect(["pid", "views"], [])
        spot = []

        def one(t, start, record):
            cols = untimed(lambda: product_columns(np, start, rows))
            mat = untimed(lambda: vec_matrix(np, start, rows, DIM_E2, 131))

            def fn():
                with db.graph_batch(batch_size=5000, expected_edge_count=3 * rows, bidirectional=True, commit_every=5000, use_wal=True) as gb:
                    with cat("caller"):
                        rws = vector_rows(mat, cols, ("pid", "views"))
                    rids = gb.create_vertices(t, rws)
                if len(rids) != rows:
                    raise RuntimeError(f"create_vertices returned {len(rids)} rids, wanted {rows}")
            if record:
                window("call", f"call{start}", fn)
                exp.add(np, cols, rows)
                for j in (0, rows // 2, rows - 1):
                    spot.append((("pid", start + j), mat[j].tolist()))
            else:
                fn()
        for k in range(warm):
            one("ProductW", 10 ** 9 + k * rows, False)
        gc.collect()
        info["cg_before"] = cg()
        for k in range(calls):
            one("Product", k * rows, True)
        c0 = product_columns(np, 0, min(rows, sc["probe_rows"]))
        probe_src.update(cols=c0, names=("pid", "views"), n=len(c0["pid"]))
        return exp, "Product", spot

    def run_l3d():
        for t in ("Article", "ArticleW"):
            ddl(f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.vid INTEGER", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
        exp = Expect(["vid"], [])
        spot = []

        def load(t, n_chunks, base, record):
            gbc = db.graph_batch(batch_size=rows, commit_every=rows, use_wal=True)
            gb = (window("open", "open", gbc.__enter__)) if record else gbc.__enter__()
            try:
                for k in range(n_chunks):
                    start = base + k * rows
                    cols = untimed(lambda: article_columns(np, start, rows))
                    mat = untimed(lambda: vec_matrix(np, start, rows, DIM_L3D, 257))

                    def fn():
                        with cat("caller"):
                            rws = vector_rows(mat, cols, ("vid",))
                        rids = gb.create_vertices(t, rws)
                        if len(rids) != rows:
                            raise RuntimeError(f"create_vertices returned {len(rids)} rids, wanted {rows}")
                    if record:
                        window("call", f"call{k}", fn)
                        exp.add(np, cols, rows)
                        for j in (0, rows - 1):
                            spot.append((("vid", start + j), mat[j].tolist()))
                    else:
                        fn()
            finally:
                if record:
                    window("close", "close", lambda: gbc.__exit__(None, None, None))
                else:
                    gbc.__exit__(None, None, None)
        load("ArticleW", warm, 10 ** 9, False)
        gc.collect()
        info["cg_before"] = cg()
        load("Article", calls, 0, True)
        c0 = article_columns(np, 0, min(rows, sc["probe_rows"]))
        probe_src.update(cols=c0, names=("vid",), n=len(c0["vid"]))
        return exp, "Article", spot

    gc.collect()
    driver = {"li": run_li, "part": run_part, "g1": run_g1, "e2": run_e2, "l3d": run_l3d}[shape]
    failed = None
    try:
        exp, tname, spot = driver()
    except BaseException as e:  # recorded: the cell is then not ok
        failed = f"{type(e).__name__}: {e}"
        info["ok"] = False
        info["problems"].append("load failed: " + failed)
        exp = tname = spot = None
    info["cg_end"] = cg()
    info["rss_end_mib"] = vm("VmRSS")
    info["supply_s"] = state["supply"]
    info["gc_total_n"] = len(gcrec)

    if failed is None:
        try:
            ok, bad, text = db_digest(db, tname, exp, spot)
            info["digest"] = {"ok": ok, "bad": bad[:5], "text": text, "cols": sorted(list(exp.s) + list(exp.g)), "table": tname}
            if not ok:
                info["ok"] = False
                info["problems"].append("stored data differs from the expectation: " + "; ".join(bad[:3]))
        except BaseException as e:
            info["ok"] = False
            info["problems"].append(f"digest failed: {type(e).__name__}: {e}")
        # standalone probe, outside every window: the same chunk of scalar rows through json.dumps and through the wheel's own json_bulk_dumps_tagged (the validation loop and the dump)
        try:
            prows = rows_of(probe_src["cols"], probe_src["names"])
            tj, tv = [], []
            for _ in range(sc["probe_reps"]):
                t = PC()
                json.dumps(prows)
                tj.append(PC() - t)
                t = PC()
                orig_tagged(prows)
                tv.append(PC() - t)
            info["probe"] = {"rows": len(prows), "json_s": statistics.median(tj), "tagged_s": statistics.median(tv), "reps": sc["probe_reps"]}
        except BaseException as e:
            info["problems"].append(f"probe failed: {type(e).__name__}: {e}")
        names_seen = set()
        for w in info["windows"]:
            names_seen.update(w["names"])
        if not names_seen:
            info["ok"] = False
            info["problems"].append("no foreign call was counted in any window: the instrumentation missed the boundary")
    tmp = args.out + ".tmp"
    with open(tmp, "w") as f:
        json.dump(info, f, indent=1)
    os.replace(tmp, args.out)
    sys.stdout.flush()
    try:
        db.close()
    except BaseException as e:  # nosec B110 - the result file is written
        print("close failed:", e)
    os._exit(0 if info["ok"] else 3)


main()

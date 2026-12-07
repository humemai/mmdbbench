"""cell.py PHASE --dir D --wheel W --shape S --size N [--which X] [--ref DIR] [--kind prop|cnt]: one phase in one fresh process.

Prints one line "RESULT_JSON {...}": ok, identity (wheel, backend, engine, maximum heap), wall seconds of the timed engine call, peak
resident set of that call, CPU seconds, bytes read and written, and what the phase checked. A phase that raises prints ok false.
"""
import argparse
import datetime as dt
import gzip
import importlib.metadata as md
import json
import os
import shutil
import sys
import time
import traceback
import zipfile
from decimal import Decimal

import common as c

T = time.perf_counter
SEED = int(os.environ["KIT_SEED"])
CHUNK = int(os.environ["KIT_CHUNK"])


def heap_bytes(text):
    return int(float(text[:-1]) * {"k": 2 ** 10, "m": 2 ** 20, "g": 2 ** 30}[text[-1].lower()])


def open_db(a, path, args, create=False, read_only=False):
    kw = {}
    if args.wheel == "jvm" and os.environ.get("KIT_HEAP"):
        kw["jvm_kwargs"] = {"heap_size": os.environ["KIT_HEAP"]}
    if create:
        return a.create_database(path, **kw)
    if read_only:
        return a.open_database(path, read_only=True, **kw)
    return a.open_database(path, **kw)


def identity(db, args):
    """Wheel, backend, engine, and the maximum heap in force. ok is false when any of them is not what the pins say."""
    dist = "arcadedb-jvm" if args.wheel == "jvm" else "arcadedb"
    info = {"wheel": dist, "wheel_version": md.version(dist), "python": sys.version.split()[0]}
    try:
        from arcadedb import _native
        native = bool(_native.enabled())
    except Exception:  # the JVM wheel has no native extension
        native = False
    info["backend"] = "native" if native else "jvm"
    info["engine"] = str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"])
    if args.wheel == "jvm":
        import jpype
        info["jdk"] = str(jpype.JClass("java.lang.System").getProperty("java.version"))
        info["max_heap_bytes"] = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory())
    else:
        from arcadedb._native import lib
        diag = lib.diag()
        info["jdk"] = str(diag.get("java"))
        info["max_heap_bytes"] = int(diag["max_heap"])
    info["isolate_args"] = os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", "")
    ok = info["wheel_version"] == os.environ["KIT_WHEEL_VERSION"] and info["backend"] == args.wheel
    ok = ok and info["engine"].startswith(os.environ["KIT_ENGINE_PREFIX"])
    if os.environ.get("KIT_HEAP"):
        want = heap_bytes(os.environ["KIT_HEAP"])
        ok = ok and 0.8 * want <= info["max_heap_bytes"] <= 1.01 * want
    info["ok"] = bool(ok)
    return info


class Timed:
    """The resource profile of the timed call: wall time, CPU, bytes, and the peak resident set from a reset at its start."""

    def __enter__(self):
        self.reset = c.reset_hwm()
        self.u = c.usage()
        self.t = T()
        return self

    def __exit__(self, *exc):
        wall = T() - self.t
        u = c.usage()
        self.res = {"wall_s": wall, "cpu_s": u[0] - self.u[0], "read_bytes": u[1] - self.u[1], "write_bytes": u[2] - self.u[2],
                    "hwm_reset": self.reset, "hwm_mib": c.proc_status_mib("VmHWM"), "anon_mib": c.proc_status_mib("RssAnon"),
                    "file_mib": c.proc_status_mib("RssFile"), "threads": c.proc_status_mib("Threads") * 1024}
        return False


def make_schema(db, shape):
    main = c.main_type(shape)
    db.command("sql", "CREATE %s TYPE %s" % ("DOCUMENT" if shape == "doc" else "VERTEX", main))
    for n, t in c.vprops(shape):
        db.command("sql", "CREATE PROPERTY %s.%s %s" % (main, n, t))
    db.command("sql", "CREATE INDEX ON %s (p_id) UNIQUE" % main)
    if shape != "doc":
        db.command("sql", "CREATE EDGE TYPE Link")
        for n, t in c.EPROPS:
            db.command("sql", "CREATE PROPERTY Link.%s %s" % (n, t))


def load(db, shape, n):
    if shape == "doc":
        db.insert_many("Doc", (c.vrow(SEED, i, False) for i in range(n)))
        return
    vec = shape == "vec"
    rids = []
    with db.graph_batch() as gb:
        for s in range(0, n, CHUNK):
            rids.extend(gb.create_vertices("Item", [c.vrow(SEED, i, vec) for i in range(s, min(n, s + CHUNK))]))
        if len(rids) != n:
            raise RuntimeError("create_vertices returned %d record ids for %d rows" % (len(rids), n))
        for s in range(0, n, CHUNK):
            src, dst, props = [], [], []
            for i in range(s, min(n, s + CHUNK)):
                for a_, b_, p in c.erows(i, n):
                    src.append(rids[a_])
                    dst.append(rids[b_])
                    props.append(p)
            gb.new_edges(src, "Link", dst, props)


EDGE_QUERIES = ["SELECT out.p_id AS e_out, in.p_id AS e_in, e_k, e_w FROM Link", "SELECT outV().p_id AS e_out, inV().p_id AS e_in, e_k, e_w FROM Link"]


def scan(db, shape, digest):
    main = c.main_type(shape)
    for r in db.query("sql", "SELECT FROM %s" % main):
        d = r.to_dict()
        digest.add(main, d.get("p_id"), d)
    if shape == "doc":
        return None
    for q in EDGE_QUERIES:
        try:
            list(db.query("sql", q + " LIMIT 1"))
        except Exception:
            continue
        for r in db.query("sql", q):
            d = r.to_dict()
            digest.add("Link", d.get("e_k"), d)
        return q
    raise RuntimeError("no edge query form worked")


def ph_expect(args):
    digest = c.Digest(args.shape, args.size)
    t0 = T()
    for i in range(args.size):
        digest.add(c.main_type(args.shape), i, c.vrow(SEED, i, args.shape == "vec"))
        if args.shape != "doc":
            for a_, b_, p in c.erows(i, args.size):
                digest.add("Link", p["e_k"], {"e_out": a_, "e_in": b_, "e_k": p["e_k"], "e_w": p["e_w"]})
    digest.save(args.ref, which="expected", schema=c.declared_schema(args.shape))
    return {"ok": digest.bad_keys == 0, "wall_s": T() - t0}


def ph_gen(args, a):
    db = open_db(a, os.path.join(args.dir, "src"), args, create=True)
    ident = identity(db, args)
    make_schema(db, args.shape)
    with Timed() as t:
        load(db, args.shape, args.size)
        db.close()
    return dict(t.res, identity=ident, db_bytes=c.du(os.path.join(args.dir, "src")), ok=ident["ok"])


def ph_digest(args, a):
    """Read every record of DIR/<which>, save the digest, and compare it with --ref. For src the reference is the generator."""
    db = open_db(a, os.path.join(args.dir, args.which), args, read_only=True)
    ident = identity(db, args)
    digest = c.Digest(args.shape, args.size)
    t0 = T()
    query = scan(db, args.shape, digest)
    wall = T() - t0
    schema = c.read_schema(db)
    db.close()
    out = os.path.join(args.dir, "digest-" + args.which)
    digest.save(out, which=args.which, schema=schema)
    diff = c.compare(args.ref, out)
    with open(os.path.join(args.ref, "meta.json")) as f:
        ref_schema = json.load(f)["schema"]
    return {"ok": ident["ok"], "identity": ident, "wall_s": wall, "diff": diff, "same": c.same(diff),
            "schema_same": schema == ref_schema, "schema_declared": schema == c.declared_schema(args.shape),
            "counts": digest.counts, "edge_query": query}


def ph_export(args, a):
    os.chdir(args.dir)
    db = open_db(a, os.path.join(args.dir, "src"), args)
    ident = identity(db, args)
    with Timed() as t:
        stats = db.command("sql", "EXPORT DATABASE file://exp.jsonl.tgz").one().to_dict()
    db.close()
    path = os.path.join(args.dir, "exports", "exp.jsonl.tgz")
    plain = 0
    with gzip.open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            plain += len(chunk)
    return dict(t.res, identity=ident, stats=stats, file_bytes=os.path.getsize(path), plain_bytes=plain, ok=ident["ok"])


def ph_import(args, a):
    src = args.export or os.path.join(args.dir, "exports", "exp.jsonl.tgz")
    if not os.path.exists(src):
        raise FileNotFoundError("no export to import: %s" % src)
    # control: decompress the export file in Python, before the database exists (no engine call is involved)
    t0 = T()
    plain = 0
    with gzip.open(src, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            plain += len(chunk)
    gunzip_s = T() - t0
    os.chdir(args.dir)
    db = open_db(a, os.path.join(args.dir, "imp"), args, create=True)
    ident = identity(db, args)
    with Timed() as t:
        row = db.command("sql", "IMPORT DATABASE file://%s" % os.path.abspath(src)).one().to_dict()
    db.close()
    return dict(t.res, identity=ident, stats=row, gunzip_s=gunzip_s, plain_bytes=plain, db_bytes=c.du(os.path.join(args.dir, "imp")), ok=ident["ok"])


def ph_backup(args, a):
    os.chdir(args.dir)
    db = open_db(a, os.path.join(args.dir, "src"), args)
    ident = identity(db, args)
    with Timed() as t:
        db.command("sql", "BACKUP DATABASE 'bk.zip'").first().to_dict()
    db.close()
    found = [os.path.join(r, "bk.zip") for r, _, f in os.walk(args.dir) if "bk.zip" in f]
    if len(found) != 1:
        raise RuntimeError("BACKUP wrote %d files named bk.zip under %s" % (len(found), args.dir))
    with open(os.path.join(args.dir, "backup_path.txt"), "w") as f:
        f.write(found[0])
    return dict(t.res, identity=ident, file_bytes=os.path.getsize(found[0]), ok=ident["ok"])


def ph_restore(args):
    with open(os.path.join(args.dir, "backup_path.txt")) as f:
        path = f.read()
    with Timed() as t:
        with zipfile.ZipFile(path) as z:
            z.extractall(os.path.join(args.dir, "rst"))
    return dict(t.res, db_bytes=c.du(os.path.join(args.dir, "rst")), ok=True)


def ph_mutate(args, a):
    dst = os.path.join(args.dir, "src_" + args.kind)
    shutil.copytree(os.path.join(args.dir, "src"), dst)
    db = open_db(a, dst, args)
    ident = identity(db, args)
    main = c.main_type(args.shape)
    with db.transaction():
        if args.kind == "prop":
            db.command("sql", "UPDATE %s SET p_long = p_long + 1 WHERE p_id = 3" % main)
        elif args.shape == "doc":
            db.command("sql", "DELETE FROM Doc WHERE p_id = 5")
        else:
            db.command("sql", "DELETE FROM Link WHERE e_k = 7")
    db.close()
    return {"ok": ident["ok"], "identity": ident, "kind": args.kind}


EPOCH = dt.datetime(1970, 1, 1)
PROBES = [("float_nan", "FLOAT", float("nan")), ("float_posinf", "FLOAT", float("inf")), ("float_neginf", "FLOAT", float("-inf")), ("float_negzero", "FLOAT", -0.0),
          ("float_max", "FLOAT", 3.4028234663852886e38), ("float_min", "FLOAT", 1.401298464324817e-45),
          ("double_nan", "DOUBLE", float("nan")), ("double_posinf", "DOUBLE", float("inf")), ("double_neginf", "DOUBLE", float("-inf")), ("double_negzero", "DOUBLE", -0.0),
          ("double_max", "DOUBLE", 1.7976931348623157e308), ("double_min", "DOUBLE", 5e-324),
          ("decimal_scale2", "DECIMAL", Decimal("1.50")), ("decimal_38_int", "DECIMAL", Decimal("12345678901234567890123456789012345678")),
          ("decimal_38_frac", "DECIMAL", Decimal("0.12345678901234567890123456789012345678")), ("decimal_negative", "DECIMAL", Decimal("-0.000001")),
          ("string_nul", "STRING", "a\u0000b"), ("string_unicode", "STRING", "é 日本語 \U0001f642"), ("string_quotes", "STRING", 'q" b\\ n\n t\t'),
          ("long_min", "LONG", -(2 ** 63)), ("long_max", "LONG", 2 ** 63 - 1),
          ("date_1900", "DATE", dt.date(1900, 1, 1)), ("datetime_ms", "DATETIME", dt.datetime(2020, 1, 2, 3, 4, 5, 678000)),
          ("datetime_us", "DATETIME_MICROS", dt.datetime(2020, 1, 2, 3, 4, 5, 678901)),
          ("list_nested", "LIST", [1, "a", [2.5, None], {"k": 1}]), ("map_nested", "MAP", {"a": 1, "b": {"c": [1, 2]}}),
          ("vector_floats", "ARRAY_OF_FLOATS", [0.5, -1.0, 3.25])]


def ph_probe(args, a):
    """Each awkward value alone in a one-record database: export, import, compare."""
    bad, ident = [], None
    for label, ptype, value in PROBES:
        base = os.path.join(args.dir, label)
        os.makedirs(base)
        try:
            db = open_db(a, os.path.join(base, "src"), args, create=True)
            ident = ident or identity(db, args)
            db.command("sql", "CREATE DOCUMENT TYPE T")
            db.command("sql", "CREATE PROPERTY T.v %s" % ptype)
            with db.transaction():
                d = db.new_document("T")
                d.set("v", value)
                d.save()
            src = [c.canon(r.to_dict().get("v")) for r in db.query("sql", "SELECT FROM T")]
            os.chdir(base)
            db.command("sql", "EXPORT DATABASE file://p.jsonl.tgz")
            db.close()
            db = open_db(a, os.path.join(base, "imp"), args, create=True)
            db.command("sql", "IMPORT DATABASE file://%s" % os.path.join(base, "exports", "p.jsonl.tgz"))
            got = [c.canon(r.to_dict().get("v")) for r in db.query("sql", "SELECT FROM T")]
            db.close()
            if len(src) != 1 or got != src:
                bad.append("%s: %s became %s" % (label, str(src)[:100], str(got)[:100]))
        except Exception as e:
            bad.append("%s: %s: %s" % (label, type(e).__name__, str(e).replace("\n", " ")[:200]))
    return {"ok": bool(ident and ident["ok"]), "identity": ident, "cases": len(PROBES), "bad": bad}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["expect", "gen", "digest", "export", "import", "backup", "restore", "mutate", "probe"])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--wheel", choices=["native", "jvm"], default="native")
    ap.add_argument("--shape", choices=c.SHAPES, default="doc")
    ap.add_argument("--size", type=int, default=0)
    ap.add_argument("--which", default="src")
    ap.add_argument("--ref", default="")
    ap.add_argument("--kind", choices=["prop", "cnt"], default="prop")
    ap.add_argument("--export", default="", help="import: the export file (default DIR/exports/exp.jsonl.tgz)")
    args = ap.parse_args()
    args.dir = os.path.abspath(args.dir)
    os.makedirs(args.dir, exist_ok=True)
    try:
        if args.phase == "expect":
            res = ph_expect(args)
        elif args.phase == "restore":
            res = ph_restore(args)
        else:
            import arcadedb
            res = globals()["ph_" + args.phase](args, arcadedb)
    except BaseException as e:  # an engine call that fails is a result: record it and exit 1
        res = {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:800]), "trace": traceback.format_exc()[-2000:]}
    sys.stdout.write("\nRESULT_JSON " + json.dumps(res, default=str) + "\n")
    sys.stdout.flush()
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())

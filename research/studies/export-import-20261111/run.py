"""export-import-20261111: one phase of the export/import study, in ONE fresh process.

Usage (run_all.sh builds the command; `python -I run.py PHASE --out OUT --wheel native|jvm [...]`):

  expect   no engine: generator -> expected digest of the data (digests/exp-*.json) and the pure generation time
  gen      create DIR/src, schema, load the synthetic data (documents: insert_many; vertices+edges: graph_batch), close. TIMED.
  digest   --which src|imp|rst|src_prop|src_cnt : open DIR/<which> read-only, count + per-property order-independent digest + schema
  export   --api sql|py : EXPORT DATABASE of DIR/src (sql: file://NAME below the cwd, py: db.export_database to an absolute path). TIMED.
  import   create DIR/imp, IMPORT DATABASE of the sql export. TIMED.
  backup   BACKUP DATABASE of DIR/src into $arcadedb.server.backupDirectory (run_all.sh points it into DIR/backups). TIMED.
  restore  unzip the backup into DIR/rst (zipfile, as the bindings tests do) . TIMED.
  mutate   --kind prop|cnt : copy DIR/src to DIR/src_<kind> and change ONE property (prop) or delete ONE record (cnt): the negative control
  probe    one tiny database per awkward value (the cases of ArcadeData/arcadedb#8871 and more): export, import, compare. Isolates failures.

Every phase appends ONE json line to OUT/rows.jsonl (also printed as `ROW ...`): wheel version, engine version the process reports, JDK, wall
seconds of the timed call, peak resident set. PEAK MEMORY = VmHWM from /proc/self/status read right after the timed call of THIS phase, in a
process that only started, opened the database and made that call (field hwm_phase names the phase; hwm_open_mib is the same counter right
after the open, the baseline). Data is deterministic from --seed. Exit code 0 when the phase finished, 1 when it raised (the row says where:
`engine` = inside the timed engine call, `harness` = anywhere else).
"""
import argparse
import array
import datetime as dt
import gzip
import hashlib
import json
import os
import random
import shutil
import struct
import sys
import time
import zipfile
from decimal import Decimal
from pathlib import Path

STUDY = "export-import-20261111"
T = time.perf_counter
MOD = 1 << 128
STAGE = "harness"

# (property, declared type). Names are plain so that no SQL keyword can be in the way.
VPROPS = [("p_id", "LONG"), ("p_str", "STRING"), ("p_long", "LONG"), ("p_bool", "BOOLEAN"), ("p_float", "FLOAT"), ("p_double", "DOUBLE"),
          ("p_dec", "DECIMAL"), ("p_date", "DATE"), ("p_dtms", "DATETIME"), ("p_dtus", "DATETIME_MICROS"), ("p_list", "LIST"), ("p_map", "MAP")]
VEC = ("p_vec", "ARRAY_OF_FLOATS")
EPROPS = [("e_k", "LONG"), ("e_w", "DOUBLE")]
DIM = 768
SPECIAL_F32 = [float("nan"), float("inf"), float("-inf"), -0.0, 3.4028234663852886e38, 1.401298464324817e-45]
SPECIAL_F64 = [float("nan"), float("inf"), float("-inf"), -0.0, 1.7976931348623157e308, 5e-324]
FIN_F32 = [-0.0, 1.5, -1.5, 3.4028234663852886e38, 1.401298464324817e-45, -3.4028234663852886e38]
FIN_F64 = [-0.0, 1.5, -1.5, 1.7976931348623157e308, 5e-324, -1.7976931348623157e308]
AWKWARD = ["", " ", 'quote " and back\\slash', "line1\nline2\ttab", "é 日本語 \U0001f642", "nul\u0000inside", "{\"json\": [1, 2]}"]
EPOCH = dt.datetime(1970, 1, 1)


def vm(key):
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith(key + ":"):
                    return int(line.split()[1]) / 1024.0
    except OSError:
        pass
    return -1.0


def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def main_type(shape):
    return "Doc" if shape == "doc" else "Item"


def vprops(shape):
    return VPROPS + ([VEC] if shape == "vec" else [])


def vrow(seed, i, variant, vec):
    """Vertex (or document) i: a pure function of (seed, i, variant, vec)."""
    r = random.Random(seed * 1000003 + i)
    mix = variant == "mix"
    sp32, sp64 = (SPECIAL_F32, SPECIAL_F64) if mix else (FIN_F32, FIN_F64)
    s_null, s_len, s_tail = r.random(), r.randrange(0, 24), "".join(r.choice("abcdefghij") for _ in range(24))
    k, sc, unscaled = r.randrange(1, 25), r.randrange(0, 13), None
    unscaled = r.randrange(-(10 ** k), 10 ** k)
    row = {"p_id": i}
    row["p_str"] = None if s_null < 0.1 else (AWKWARD[(i // 50) % len(AWKWARD)] if i % 50 == 7 else "name-%d-%s" % (i, s_tail[:s_len]))
    row["p_long"] = -(2 ** 63) if i % 997 == 5 else (2 ** 63 - 1 if i % 997 == 6 else r.randrange(-(2 ** 40), 2 ** 40))
    row["p_bool"] = r.choice([True, False, None])
    fv, dv = f32((r.random() - 0.5) * 1e6), (r.random() - 0.5) * 1e9
    row["p_float"] = f32(sp32[(i // 41) % 6]) if i % 41 == 3 else fv
    row["p_double"] = sp64[(i // 43) % 6] if i % 43 == 5 else dv
    if i % 53 == 11:
        row["p_dec"] = Decimal("12345678901234567890123456789012345678E-%d" % r.randrange(0, 38))
    elif i % 59 == 13:
        row["p_dec"] = Decimal("1.50")
    else:
        row["p_dec"] = Decimal("%dE-%d" % (unscaled, sc))
    row["p_date"] = (dt.datetime(1970, 1, 1) + dt.timedelta(days=r.randrange(-20000, 30000))).date()
    row["p_dtms"] = EPOCH + dt.timedelta(milliseconds=r.randrange(-10 ** 12, 4 * 10 ** 12))
    row["p_dtus"] = EPOCH + dt.timedelta(microseconds=r.randrange(-10 ** 15, 4 * 10 ** 15))
    row["p_list"] = [i, "x%d" % (i % 10), r.random(), [1, 2, i % 3], True]
    row["p_map"] = {"a": i, "b": "v%d" % (i % 7), "c": r.random(), "d": {"e": [1, 2.5, "z"]}}
    if vec:
        row["p_vec"] = array.array("f", [r.random() * 2 - 1 for _ in range(DIM)]).tolist()
    return row


def erows(i, n):
    """The 5 edges of vertex i: (src id, dst id, props)."""
    for j in range(5):
        yield i, (i * 7919 + (j + 1) * 104729 + 13) % n, {"e_k": i * 5 + j, "e_w": float((i * 31 + j) % 1000) / 8.0}


def canon(v):
    if v is None:
        return "N"
    if isinstance(v, bool):
        return "b1" if v else "b0"
    if isinstance(v, int):
        return "i%d" % v
    if isinstance(v, float):
        return "fnan" if v != v else "f" + v.hex()
    if isinstance(v, Decimal):
        s, d, e = v.as_tuple()
        return "D%d:%s:%s" % (s, "".join(map(str, d)), e)
    if isinstance(v, dt.datetime):
        if v.tzinfo is not None:
            v = v.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return "t" + v.isoformat()
    if isinstance(v, dt.date):
        return "d" + v.isoformat()
    if isinstance(v, str):
        return "s" + json.dumps(v)
    if isinstance(v, (bytes, bytearray)):
        return "x" + bytes(v).hex()
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(str(k)) + ":" + canon(x) for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(canon(x) for x in v) + "]"
    if hasattr(v, "tolist"):
        return canon(v.tolist())
    return "?" + type(v).__name__ + ":" + str(v)


def payload(prop, v):
    if prop == "p_vec" and v is not None:
        return b"v" + array.array("f", v).tobytes()
    return canon(v).encode("utf-8", "surrogatepass")


class Digest:
    """Order-independent: per (type.property) the sum mod 2**128 of blake2b(type|prop|key|canonical value), plus counts. Records with a key
    are also written to a recs file (type, key, prop, 64-bit hash) when asked, so that a difference can be listed per record."""

    def __init__(self, declared, recs_path=None):
        self.declared, self.counts, self.props = declared, {}, {}
        self.recs = gzip.open(recs_path, "wt") if recs_path else None

    def add(self, typ, key, d):
        self.counts[typ] = self.counts.get(typ, 0) + 1
        names = list(self.declared.get(typ, ()))
        names += [p for p in d if p not in names and not p.startswith("@")]
        for p in names:
            v = d.get(p)
            h = int.from_bytes(hashlib.blake2b(("%s\x1f%s\x1f%s\x1f" % (typ, p, key)).encode() + payload(p, v), digest_size=16).digest(), "big")
            acc = self.props.setdefault(typ + "." + p, [0, 0, 0])
            acc[0] = (acc[0] + h) % MOD
            acc[1 if v is not None else 2] += 1
            if self.recs:
                self.recs.write("%s\t%s\t%s\t%016x\n" % (typ, key, p, h >> 64))

    def result(self):
        if self.recs:
            self.recs.close()
        return {"counts": self.counts, "props": {k: ["%032x" % v[0], v[1], v[2]] for k, v in sorted(self.props.items())}}


def declared_of(shape):
    d = {main_type(shape): [n for n, _ in vprops(shape)]}
    if shape != "doc":
        d["Link"] = ["e_out", "e_in"] + [n for n, _ in EPROPS]
    return d


def du(path):
    tot = 0
    for root, _dirs, files in os.walk(path):
        for fn in files:
            try:
                tot += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return tot


def import_arcadedb():
    import arcadedb as a
    return a


def open_db(a, path, args, create=False, read_only=False):
    kw = {}
    if args.wheel == "jvm" and args.heap:
        kw["jvm_kwargs"] = {"heap_size": args.heap}
    if create:
        return a.create_database(path, **kw)
    if read_only:
        return a.open_database(path, read_only=True, **kw)
    return a.open_database(path, **kw)


def identity(a, db, args):
    import importlib.metadata as md
    dist = "arcadedb-jvm" if args.wheel == "jvm" else "arcadedb"
    info = {"wheel_dist": dist, "wheel_version": md.version(dist), "python": sys.version.split()[0], "arcadedb_file": getattr(a, "__file__", "?")}
    try:
        from arcadedb import _native
        info["backend_native"] = bool(_native.enabled())
    except Exception as e:  # the JVM wheel has no native extension
        info["backend_native"] = False
        info["native_probe"] = type(e).__name__
    info["backend_ok"] = info["backend_native"] == (args.wheel == "native")
    try:
        import numpy
        info["numpy"] = numpy.__version__
    except ImportError:
        info["numpy"] = None
    try:
        info["engine_version"] = str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"])
    except Exception as e:
        info["engine_version"] = "unknown(%s)" % type(e).__name__
    if args.wheel == "jvm":
        import jpype
        info["jdk"] = str(jpype.JClass("java.lang.System").getProperty("java.version"))
        info["max_heap_mib"] = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory() / 1048576)
    else:
        info["jdk"] = "native-image"
    try:
        info["cpus"] = len(os.sched_getaffinity(0))
    except Exception:
        pass
    return info


def schema_of(db):
    """types -> {props: [[name, type]], indexes: [[props, unique, type]]}, from `SELECT FROM schema:types` (shape of the rows read defensively)."""
    out = {}
    try:
        for r in db.query("sql", "SELECT FROM schema:types"):
            d = r.to_dict()
            name = d.get("name")
            props = d.get("properties") or []
            idxs = d.get("indexes") or []
            out[str(name)] = {
                "category": str(d.get("type")),
                "props": sorted([str(p.get("name")), str(p.get("type"))] for p in props if isinstance(p, dict)),
                "indexes": sorted([sorted(str(x) for x in (ix.get("properties") or [])), bool(ix.get("unique")), str(ix.get("type"))] for ix in idxs if isinstance(ix, dict)),
            }
    except Exception as e:
        out["__error__"] = "%s: %s" % (type(e).__name__, str(e)[:200])
    return out


def make_schema(db, shape):
    main = main_type(shape)
    db.command("sql", "CREATE %s TYPE %s" % ("DOCUMENT" if shape == "doc" else "VERTEX", main))
    for n, t in vprops(shape):
        db.command("sql", "CREATE PROPERTY %s.%s %s" % (main, n, t))
    db.command("sql", "CREATE INDEX ON %s (p_id) UNIQUE" % main)
    if shape != "doc":
        db.command("sql", "CREATE EDGE TYPE Link")
        for n, t in EPROPS:
            db.command("sql", "CREATE PROPERTY Link.%s %s" % (n, t))


def load(db, args):
    n, vec = args.size, args.shape == "vec"
    if args.shape == "doc":
        db.insert_many("Doc", (vrow(args.seed, i, args.variant, False) for i in range(n)))
        return
    rids = []
    with db.graph_batch() as gb:
        for s in range(0, n, 50000):
            rids.extend(gb.create_vertices("Item", [vrow(args.seed, i, args.variant, vec) for i in range(s, min(n, s + 50000))]))
        if len(rids) != n:
            raise RuntimeError("create_vertices returned %d RIDs for %d rows" % (len(rids), n))
        for s in range(0, n, 20000):
            src, dst, props = [], [], []
            for i in range(s, min(n, s + 20000)):
                for a_, b_, p in erows(i, n):
                    src.append(rids[a_])
                    dst.append(rids[b_])
                    props.append(p)
            gb.new_edges(src, "Link", dst, props)


EDGE_QUERIES = ["SELECT out.p_id AS e_out, in.p_id AS e_in, e_k, e_w FROM Link", "SELECT outV().p_id AS e_out, inV().p_id AS e_in, e_k, e_w FROM Link"]


def scan(db, shape, dg):
    main = main_type(shape)
    for r in db.query("sql", "SELECT FROM %s" % main):
        d = r.to_dict()
        dg.add(main, d.get("p_id"), d)
    if shape == "doc":
        return None
    used = None
    for q in EDGE_QUERIES:
        try:
            list(db.query("sql", q + " LIMIT 1"))
        except Exception:
            continue
        used = q
        break
    if used is None:
        raise RuntimeError("no edge query form worked: %s" % EDGE_QUERIES)
    for r in db.query("sql", used):
        d = r.to_dict()
        dg.add("Link", d.get("e_k"), d)
    return used


def tag_of(args):
    return "%s-%d-%s-%s-r%d" % (args.wheel, args.size, args.shape, args.variant, args.rep)


def records_of(args):
    return args.size if args.shape == "doc" else args.size * 6


def emit(args, **kw):
    row = {"study": STUDY, "phase": args.phase, "wheel": args.wheel, "shape": args.shape, "variant": args.variant, "size": args.size,
           "rep": args.rep, "seed": args.seed, "which": args.which if args.phase == "digest" else None, "api": args.api if args.phase == "export" else None,
           "kind": args.kind if args.phase == "mutate" else None, "records": records_of(args), "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    row.update(kw)
    line = json.dumps(row, default=str, sort_keys=True) + "\n"
    fd = os.open(os.path.join(args.out, "rows.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, line.encode())
    finally:
        os.close(fd)
    sys.stdout.write("ROW " + line)
    sys.stdout.flush()


def memfields(args, hwm_open):
    return {"hwm_mib": round(vm("VmHWM"), 1), "rss_mib": round(vm("VmRSS"), 1), "hwm_open_mib": round(hwm_open, 1), "hwm_phase": args.phase}


# ----------------------------------------------------------------------------------------------------------------------------- phases
def ph_expect(args):
    os.makedirs(os.path.join(args.out, "digests"), exist_ok=True)
    vec = args.shape == "vec"
    t0 = T()
    for i in range(args.size):
        vrow(args.seed, i, args.variant, vec)
        if args.shape != "doc":
            for _ in erows(i, args.size):
                pass
    gen_s = T() - t0
    name = "exp-%d-%s-%s" % (args.size, args.shape, args.variant)
    recs = os.path.join(args.out, "digests", name + ".recs.gz") if args.size <= args.recs_max else None
    dg = Digest(declared_of(args.shape), recs)
    main = main_type(args.shape)
    t0 = T()
    for i in range(args.size):
        dg.add(main, i, vrow(args.seed, i, args.variant, vec))
        if args.shape != "doc":
            for a_, b_, p in erows(i, args.size):
                dg.add("Link", p["e_k"], {"e_out": a_, "e_in": b_, "e_k": p["e_k"], "e_w": p["e_w"]})
    res = dg.result()
    res.update({"tag": name, "which": "expected", "generate_s": gen_s, "digest_s": T() - t0, "recs": os.path.basename(recs) if recs else None})
    with open(os.path.join(args.out, "digests", name + ".json"), "w") as f:
        json.dump(res, f)
    return {"generate_s": round(gen_s, 3), "digest_s": round(res["digest_s"], 3)}, 0.0


def ph_gen(args):
    global STAGE
    a = import_arcadedb()
    rd = Path(args.dir)
    rd.mkdir(parents=True, exist_ok=True)
    os.chdir(rd)
    db = open_db(a, str(rd / "src"), args, create=True)
    ident = identity(a, db, args)
    make_schema(db, args.shape)
    hwm_open = vm("VmHWM")
    STAGE = "engine"
    t0 = T()
    load(db, args)
    t1 = T()
    db.close()
    t2 = T()
    STAGE = "harness"
    out = {"load_s": round(t1 - t0, 4), "close_s": round(t2 - t1, 4), "wall_s": round(t2 - t0, 4), "db_bytes": du(rd / "src"), **ident}
    return out, hwm_open


def ph_digest(args):
    a = import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    db = open_db(a, str(rd / args.which), args, read_only=True)
    ident = identity(a, db, args)
    hwm_open = vm("VmHWM")
    name = "%s-%s" % (tag_of(args), args.which)
    os.makedirs(os.path.join(args.out, "digests"), exist_ok=True)
    recs = os.path.join(args.out, "digests", name + ".recs.gz") if args.size <= args.recs_max else None
    dg = Digest(declared_of(args.shape), recs)
    t0 = T()
    q = scan(db, args.shape, dg)
    wall = T() - t0
    res = dg.result()
    res.update({"tag": name, "which": args.which, "schema": schema_of(db), "edge_query": q, "recs": os.path.basename(recs) if recs else None, "scan_s": wall})
    db.close()
    with open(os.path.join(args.out, "digests", name + ".json"), "w") as f:
        json.dump(res, f)
    return {"wall_s": round(wall, 4), "counts": res["counts"], "edge_query": q, **ident}, hwm_open


def ph_export(args):
    global STAGE
    a = import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    db = open_db(a, str(rd / "src"), args)
    ident = identity(a, db, args)
    hwm_open = vm("VmHWM")
    fname = "exp-%s.jsonl.tgz" % args.api
    STAGE = "engine"
    t0 = T()
    if args.api == "sql":
        stats = db.command("sql", "EXPORT DATABASE file://%s" % fname).one().to_dict()
        path = rd / "exports" / fname
    else:
        os.makedirs(rd / "exports-py", exist_ok=True)
        path = rd / "exports-py" / fname
        stats = db.export_database(str(path))
    wall = T() - t0
    STAGE = "harness"
    mem = memfields(args, hwm_open)
    db.close()
    plain = 0
    with gzip.open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            plain += len(chunk)
    return {"wall_s": round(wall, 4), "file_bytes": os.path.getsize(path), "plain_bytes": plain, "stats": stats, "path": str(path), **ident}, mem


def ph_import(args):
    global STAGE
    a = import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    src = rd / "exports" / "exp-sql.jsonl.tgz"
    if not src.exists():
        raise FileNotFoundError("no sql export to import: %s" % src)
    db = open_db(a, str(rd / "imp"), args, create=True)
    ident = identity(a, db, args)
    hwm_open = vm("VmHWM")
    STAGE = "engine"
    t0 = T()
    try:
        row = db.command("sql", "IMPORT DATABASE %s" % src.resolve().as_uri()).one().to_dict()
    finally:
        wall = T() - t0
        STAGE = "harness"
    mem = memfields(args, hwm_open)
    db.close()
    return {"wall_s": round(wall, 4), "stats": row, "db_bytes": du(rd / "imp"), **ident}, mem


def ph_backup(args):
    global STAGE
    a = import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    want = os.environ.get("arcadedb.server.backupDirectory", "")
    db = open_db(a, str(rd / "src"), args)
    ident = identity(a, db, args)
    hwm_open = vm("VmHWM")
    STAGE = "engine"
    t0 = T()
    res = db.command("sql", "BACKUP DATABASE 'bk.zip'").first().to_dict()
    wall = T() - t0
    STAGE = "harness"
    mem = memfields(args, hwm_open)
    name = str(db.get_name())
    db.close()
    found = [os.path.join(r, "bk.zip") for r, _d, f in os.walk(rd) if "bk.zip" in f]
    if not found:
        raise RuntimeError("BACKUP wrote no bk.zip under %s (setting wanted: %r, result row: %s)" % (rd, want, res))
    (rd / "backup_path.txt").write_text(found[0])
    return {"wall_s": round(wall, 4), "file_bytes": os.path.getsize(found[0]), "backup_path": found[0], "backup_dir_wanted": want,
            "backup_dir_in_force": os.path.dirname(os.path.dirname(found[0])) == want, "db_name": name, "result": res, **ident}, mem


def ph_restore(args):
    global STAGE
    rd = Path(args.dir)
    os.chdir(rd)
    zp = Path((rd / "backup_path.txt").read_text())
    hwm_open = vm("VmHWM")
    STAGE = "engine"
    t0 = T()
    with zipfile.ZipFile(zp) as z:
        z.extractall(rd / "rst")
    wall = T() - t0
    STAGE = "harness"
    return {"wall_s": round(wall, 4), "db_bytes": du(rd / "rst"), "restore_by": "zipfile.extractall (stdlib, in the Python process)"}, hwm_open


def ph_mutate(args):
    a = import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    dst = rd / ("src_" + args.kind)
    shutil.copytree(rd / "src", dst)
    db = open_db(a, str(dst), args)
    ident = identity(a, db, args)
    main = main_type(args.shape)
    with db.transaction():
        if args.kind == "prop":
            what = "%s.p_long of p_id 3 plus 1" % main
            db.command("sql", "UPDATE %s SET p_long = p_long + 1 WHERE p_id = 3" % main)
        elif args.shape == "doc":
            what = "Doc with p_id 5 deleted"
            db.command("sql", "DELETE FROM Doc WHERE p_id = 5")
        else:
            what = "Link with e_k 7 deleted"
            db.command("sql", "DELETE FROM Link WHERE e_k = 7")
    db.close()
    return {"mutation": what, **ident}, 0.0


PROBES = [("float_nan", "FLOAT", float("nan")), ("float_posinf", "FLOAT", float("inf")), ("float_neginf", "FLOAT", float("-inf")), ("float_negzero", "FLOAT", -0.0),
          ("float_max", "FLOAT", 3.4028234663852886e38), ("float_min", "FLOAT", 1.401298464324817e-45),
          ("double_nan", "DOUBLE", float("nan")), ("double_posinf", "DOUBLE", float("inf")), ("double_neginf", "DOUBLE", float("-inf")), ("double_negzero", "DOUBLE", -0.0),
          ("double_max", "DOUBLE", 1.7976931348623157e308), ("double_min", "DOUBLE", 5e-324),
          ("decimal_scale2", "DECIMAL", Decimal("1.50")), ("decimal_38_int", "DECIMAL", Decimal("12345678901234567890123456789012345678")),
          ("decimal_38_frac", "DECIMAL", Decimal("0.12345678901234567890123456789012345678")), ("decimal_negative", "DECIMAL", Decimal("-0.000001")),
          ("string_nul", "STRING", "a\u0000b"), ("string_unicode", "STRING", "é 日本語 \U0001f642"), ("string_quotes", "STRING", 'q" b\\ n\n t\t'),
          ("long_min", "LONG", -(2 ** 63)), ("long_max", "LONG", 2 ** 63 - 1),
          ("date_1900", "DATE", dt.date(1900, 1, 1)), ("datetime_ms", "DATETIME", dt.datetime(2020, 1, 2, 3, 4, 5, 678000)),
          ("datetime_us", "DATETIME_MICROS", dt.datetime(2020, 1, 2, 3, 4, 5, 678901)),
          ("list_nested", "LIST", [1, "a", [2.5, None], {"k": 1}]), ("map_nested", "MAP", {"a": 1, "b": {"c": [1, 2]}}),
          ("vector_floats", "ARRAY_OF_FLOATS", [0.5, -1.0, 3.25])]


def one_probe(a, args, rd, label, ptype, val):
    base = rd / label
    base.mkdir(parents=True, exist_ok=True)
    row = {"case": label, "ptype": ptype, "stage": "load", "ok": False}
    try:
        db = open_db(a, str(base / "src"), args, create=True)
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.v %s" % ptype)
        with db.transaction():
            d = db.new_document("T")
            d.set("v", val)
            d.save()
        got = [r.to_dict().get("v") for r in db.query("sql", "SELECT FROM T")]
        row["src"] = canon(got[0])[:120] if len(got) == 1 else "count=%d" % len(got)
        row["stage"] = "export"
        os.chdir(base)
        db.command("sql", "EXPORT DATABASE file://p.jsonl.tgz")
        db.close()
        row["stage"] = "import"
        db2 = open_db(a, str(base / "imp"), args, create=True)
        db2.command("sql", "IMPORT DATABASE %s" % (base / "exports" / "p.jsonl.tgz").resolve().as_uri())
        row["stage"] = "compare"
        got2 = [r.to_dict().get("v") for r in db2.query("sql", "SELECT FROM T")]
        db2.close()
        row["imp"] = canon(got2[0])[:120] if len(got2) == 1 else "count=%d" % len(got2)
        row["ok"] = row["src"] == row["imp"] and len(got) == 1
        row["stage"] = "done"
    except Exception as e:
        row["error"] = "%s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:300])
    return row


def ph_probe(args):
    a = import_arcadedb()
    rd = Path(args.dir)
    rd.mkdir(parents=True, exist_ok=True)
    os.chdir(rd)
    hwm_open = vm("VmHWM")
    rows = [one_probe(a, args, rd, label, ptype, val) for label, ptype, val in PROBES]
    db = open_db(a, str(rd / "ident"), args, create=True)
    ident = identity(a, db, args)
    db.close()
    for r in rows:
        emit(args, **r, **ident)
    bad = [r["case"] for r in rows if not r["ok"]]
    return {"cases": len(rows), "failed": bad, **ident}, hwm_open


PHASES = {"expect": ph_expect, "gen": ph_gen, "digest": ph_digest, "export": ph_export, "import": ph_import, "backup": ph_backup, "restore": ph_restore,
          "mutate": ph_mutate, "probe": ph_probe}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=sorted(PHASES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--dir", default=None)
    ap.add_argument("--wheel", default="none", choices=["native", "jvm", "none"])
    ap.add_argument("--shape", default="graph", choices=["doc", "graph", "vec"])
    ap.add_argument("--variant", default="mix", choices=["mix", "fin"])
    ap.add_argument("--size", type=int, default=10000)
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--seed", type=int, default=20261111)
    ap.add_argument("--which", default="src")
    ap.add_argument("--api", default="sql", choices=["sql", "py"])
    ap.add_argument("--kind", default="prop", choices=["prop", "cnt"])
    ap.add_argument("--recs-max", type=int, default=50000, dest="recs_max")
    ap.add_argument("--heap", default=os.environ.get("HEAP", ""))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    t_start = T()
    try:
        out, hwm_open = PHASES[args.phase](args)
        mem = hwm_open if isinstance(hwm_open, dict) else memfields(args, hwm_open)
        if args.phase != "probe":
            emit(args, ok=True, total_s=round(T() - t_start, 3), **out, **mem)
        else:
            emit(args, ok=not out["failed"], summary=True, total_s=round(T() - t_start, 3), **out, **mem)
        return 0
    except BaseException as e:  # a failed engine call is a RESULT, not a crash: record it and exit 1
        emit(args, ok=False, where=STAGE, error="%s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:600]), total_s=round(T() - t_start, 3),
             hwm_mib=round(vm("VmHWM"), 1), rss_mib=round(vm("VmRSS"), 1), hwm_phase=args.phase)
        return 1


if __name__ == "__main__":
    sys.exit(main())

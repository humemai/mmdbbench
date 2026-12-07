"""export-profile-20261112: one phase of the EXPORT / IMPORT profile study, in ONE fresh process. README.md has the question, the arms and the rules.

Usage (run_all.sh builds the command): python -I prof.py PHASE --out OUT --wheel native|jvm --dir RD --shape vec|graph --size N [...]

  gen      create RD/src, schema (the eix schema: unique index on p_id, NO vector index), load the eix generator's data, close.
  digest   --which NAME: read RD/NAME read-only, digest it, compare with the eix generator's expected digest (--expected PATH).
  scan     --which NAME: count(*), sum(p_long), sum(p_vec.size()) over Item (decode floor, no text).
  export   --src NAME --tag TAG [--jfr]: EXPORT DATABASE file://exp-TAG.jsonl.tgz of RD/NAME (written below RD/exports). TIMED.
  import   --fromtag TAG --dst NAME --tag TAG [--jfr]: create RD/NAME, IMPORT DATABASE of RD/exports/exp-TAG.jsonl.tgz. TIMED.
  mkidx    --src NAME --dst NAME2 --tag TAG [--jfr]: copy RD/NAME to RD/NAME2, then CREATE INDEX LSM_VECTOR on Item(p_vec). The index call is TIMED.
  search   --which NAME: first vectorNeighbors search of the database (the index graph may be built lazily at the first search). TIMED.
  bytes    --fromtag TAG: gunzip the export, bytes of text per float, gzip -6 of the plain file (CLI and zlib), all timed, no engine.

--jfr (jvm wheel only): a jdk.jfr.Recording with the `profile` configuration (plus jdk.CPUTimeSample when the JVM has it) is started right before
the timed engine call and stopped right after it, then dumped to OUT/jfr/<wheel>-<size>-<shape>-<tag>-<phase>.jfr. The engine and the data
generator are the ones of the eix study (repros/export-import-20261111/run.py, imported read-only, never copied or edited).
Every phase appends ONE json line to OUT/rows.jsonl. Exit code 0 when the phase finished, 1 when it raised (the row says where).
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import zlib
from pathlib import Path

STUDY = "export-profile-20261112"
EIX_DIR = Path("$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-import-20261111")
_spec = importlib.util.spec_from_file_location("eix_run", str(EIX_DIR / "run.py"))
eix = importlib.util.module_from_spec(_spec)
sys.modules["eix_run"] = eix
_spec.loader.exec_module(eix)
T = time.perf_counter
STAGE = "harness"
INDEX_SQL = 'CREATE INDEX ON Item (p_vec) LSM_VECTOR METADATA {"dimensions": 768, "similarity": "COSINE"}'


def jvm_where(args):
    if args.wheel != "jvm":
        return {}
    try:
        import jpype
        if not jpype.isJVMStarted():
            return {}
        S = jpype.JClass("java.lang.System")
        return {"jdk_mode": args.jdk, "java_home": str(S.getProperty("java.home")), "java_runtime_version": str(S.getProperty("java.runtime.version")),
                "java_vendor_version": str(S.getProperty("java.vendor.version"))}
    except Exception as e:  # noqa: BLE001
        return {"jdk_mode": args.jdk, "jvm_where_error": str(e)[:100]}


def emit(args, **kw):
    row = {"study": STUDY, "phase": args.phase, "tag": args.tag, "wheel": args.wheel, "shape": args.shape, "variant": args.variant, "size": args.size,
           "seed": args.seed, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    row.update(jvm_where(args))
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
    return {"hwm_mib": round(eix.vm("VmHWM"), 1), "rss_mib": round(eix.vm("VmRSS"), 1), "hwm_open_mib": round(hwm_open, 1), "hwm_phase": args.phase}


def jfr_path(args):
    d = Path(args.out) / "jfr"
    d.mkdir(parents=True, exist_ok=True)
    return d / ("%s-%d-%s-%s-%s.jfr" % (args.wheel, args.size, args.shape, args.tag, args.phase))


def jfr_start(args):
    """Start the recording right before the timed call. Returns (recording, info) or (None, info) when not asked or not possible."""
    info = {"jfr": False}
    if not args.jfr:
        return None, info
    if args.wheel != "jvm":
        info["jfr_error"] = "native wheel: no JFR"
        return None, info
    import jpype
    R = jpype.JClass("jdk.jfr.Recording")
    C = jpype.JClass("jdk.jfr.Configuration")
    rec = R(C.getConfiguration("profile"))
    rec.setName("exprof-%s" % args.tag)
    try:  # JDK 25: CPU-time based sampler, off in profile.jfc; a cross-check of the wall-clock samplers, never required
        rec.enable("jdk.CPUTimeSample").with_("throttle", "10ms")
        info["cpu_time_sample_requested"] = True
    except Exception as e:  # noqa: BLE001
        info["cpu_time_sample_requested"] = False
        info["cpu_time_sample_error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
    rec.start()
    info["jfr"] = True
    return rec, info


def jfr_stop(rec, info, args):
    if rec is None:
        return info
    import jpype
    rec.stop()
    p = jfr_path(args)
    rec.dump(jpype.JClass("java.nio.file.Path").of(str(p)))
    rec.close()
    info["jfr_path"] = str(p)
    info["jfr_bytes"] = os.path.getsize(p)
    return info


def use_external_jdk():
    """The JVM wheel always starts its OWN bundled jlinked runtime (arcadedb/jvm.py `get_bundled_jre_lib_path`, JAVA_HOME is ignored) and that runtime has no jdk.jfr
    module (15 modules, found in the first smoke). To profile with JFR the wheel's own jars and flags are run on the full Temurin 25.0.5 tree of the eix study: only the
    JVM library path is swapped, and the wheel's AOT cache (built for the bundled runtime) is switched off. Control arms (`--jdk bundled`) run the stock path."""
    import arcadedb.jvm as jv
    lib = Path(os.environ["JAVA_HOME"]) / "lib" / "server" / "libjvm.so"
    if not lib.exists():
        raise FileNotFoundError(str(lib))
    jv.get_bundled_jre_lib_path = lambda: str(lib)
    jv._aot_flags = lambda *a, **k: []


def indexes_of(db):
    """The index definitions as the engine lists them (`SELECT FROM schema:indexes`), as short strings. The eix `schema_of` returns NO properties and NO indexes on the JVM
    wheel (nested Java lists are not dicts there: its digests/*.json hold `props: []` and `indexes: []` for the JVM wheel), so it cannot be used to see an index."""
    out = []
    try:
        for r in db.query("sql", "SELECT FROM schema:indexes"):
            d = r.to_dict()
            out.append(", ".join("%s=%s" % (k, str(v)[:80]) for k, v in sorted(d.items()))[:400])
    except Exception as e:  # noqa: BLE001
        out.append("ERROR %s: %s" % (type(e).__name__, str(e)[:200]))
    return out


def open_rd(args):
    if args.wheel == "jvm" and args.jdk == "external":
        use_external_jdk()
    a = eix.import_arcadedb()
    rd = Path(args.dir)
    rd.mkdir(parents=True, exist_ok=True)
    os.chdir(rd)
    return a, rd


# ---------------------------------------------------------------------------------------------------------------------------------- phases
def ph_gen(args):
    global STAGE
    a, rd = open_rd(args)
    db = eix.open_db(a, str(rd / "src"), args, create=True)
    ident = eix.identity(a, db, args)
    eix.make_schema(db, args.shape)
    hwm_open = eix.vm("VmHWM")
    STAGE = "engine"
    t0 = T()
    eix.load(db, args)
    t1 = T()
    db.close()
    t2 = T()
    STAGE = "harness"
    return {"load_s": round(t1 - t0, 4), "close_s": round(t2 - t1, 4), "wall_s": round(t2 - t0, 4), "db_bytes": eix.du(rd / "src"), **ident}, hwm_open


def ph_digest(args):
    a, rd = open_rd(args)
    db = eix.open_db(a, str(rd / args.which), args, read_only=True)
    ident = eix.identity(a, db, args)
    hwm_open = eix.vm("VmHWM")
    dg = eix.Digest(eix.declared_of(args.shape), None)
    t0 = T()
    q = eix.scan(db, args.shape, dg)
    wall = T() - t0
    res = dg.result()
    schema = eix.schema_of(db)
    indexes = indexes_of(db)
    db.close()
    exp = json.load(open(args.expected)) if args.expected else None
    same = None if exp is None else (exp["counts"] == res["counts"] and exp["props"] == res["props"])
    diff = []
    if exp is not None and not same:
        for k in sorted(set(exp["props"]) | set(res["props"])):
            if exp["props"].get(k) != res["props"].get(k):
                diff.append(k)
        if exp["counts"] != res["counts"]:
            diff.append("counts %s vs %s" % (res["counts"], exp["counts"]))
    os.makedirs(os.path.join(args.out, "digests"), exist_ok=True)
    name = "%s-%d-%s-%s-%s.json" % (args.wheel, args.size, args.shape, args.tag, args.which)
    with open(os.path.join(args.out, "digests", name), "w") as f:
        json.dump({"counts": res["counts"], "props": res["props"], "schema": schema}, f)
    idx = indexes
    return {"wall_s": round(wall, 4), "which": args.which, "counts": res["counts"], "edge_query": q, "matches_expected": same, "expected_file": args.expected,
            "differs_in": diff[:20], "indexes": idx, **ident}, hwm_open


def ph_scan(args):
    global STAGE
    a, rd = open_rd(args)
    db = eix.open_db(a, str(rd / args.which), args, read_only=True)
    ident = eix.identity(a, db, args)
    hwm_open = eix.vm("VmHWM")
    out = {}
    STAGE = "engine"
    qs = [("count", "SELECT count(*) AS v FROM Item"), ("sum_p_long", "SELECT sum(p_long) AS v FROM Item")]
    if args.shape == "vec":
        qs.append(("sum_p_vec_size", "SELECT sum(p_vec.size()) AS v FROM Item"))
    for name, sql in qs:
        t0 = T()
        v = db.query("sql", sql).first().get("v")
        out[name + "_s"] = round(T() - t0, 4)
        out[name] = str(v)
    STAGE = "harness"
    mem = memfields(args, hwm_open)
    db.close()
    return {"which": args.which, **out, **ident}, mem


def ph_export(args):
    global STAGE
    a, rd = open_rd(args)
    db = eix.open_db(a, str(rd / args.src), args)
    ident = eix.identity(a, db, args)
    hwm_open = eix.vm("VmHWM")
    fname = "exp-%s.jsonl.tgz" % args.tag
    rec, info = jfr_start(args)
    STAGE = "engine"
    t0 = T()
    try:
        stats = db.command("sql", "EXPORT DATABASE file://%s" % fname).one().to_dict()
    finally:
        wall = T() - t0
        STAGE = "harness"
        info = jfr_stop(rec, info, args)
    mem = memfields(args, hwm_open)
    db.close()
    path = rd / "exports" / fname
    return {"wall_s": round(wall, 4), "src": args.src, "file_bytes": os.path.getsize(path), "stats": stats, "path": str(path), **info, **ident}, mem


def ph_import(args):
    global STAGE
    a, rd = open_rd(args)
    src = rd / "exports" / ("exp-%s.jsonl.tgz" % args.fromtag)
    if not src.exists():
        raise FileNotFoundError("no export to import: %s" % src)
    db = eix.open_db(a, str(rd / args.dst), args, create=True)
    ident = eix.identity(a, db, args)
    hwm_open = eix.vm("VmHWM")
    rec, info = jfr_start(args)
    STAGE = "engine"
    t0 = T()
    try:
        row = db.command("sql", "IMPORT DATABASE %s" % src.resolve().as_uri()).one().to_dict()
    finally:
        wall = T() - t0
        STAGE = "harness"
        info = jfr_stop(rec, info, args)
    mem = memfields(args, hwm_open)
    indexes = indexes_of(db)
    db.close()
    idx = indexes
    return {"wall_s": round(wall, 4), "fromtag": args.fromtag, "dst": args.dst, "stats": row, "db_bytes": eix.du(rd / args.dst), "indexes": idx, **info, **ident}, mem


def ph_mkidx(args):
    global STAGE
    a, rd = open_rd(args)
    shutil.copytree(rd / args.src, rd / args.dst)
    db = eix.open_db(a, str(rd / args.dst), args)
    ident = eix.identity(a, db, args)
    hwm_open = eix.vm("VmHWM")
    rec, info = jfr_start(args)
    STAGE = "engine"
    t0 = T()
    try:
        db.command("sql", INDEX_SQL)
    finally:
        wall = T() - t0
        STAGE = "harness"
        info = jfr_stop(rec, info, args)
    mem = memfields(args, hwm_open)
    t1 = T()
    indexes = indexes_of(db)
    db.close()
    close_s = T() - t1
    idx = indexes
    return {"wall_s": round(wall, 4), "close_s": round(close_s, 4), "src": args.src, "dst": args.dst, "sql": INDEX_SQL, "db_bytes": eix.du(rd / args.dst),
            "indexes": idx, **info, **ident}, mem


def ph_search(args):
    global STAGE
    a, rd = open_rd(args)
    db = eix.open_db(a, str(rd / args.which), args, read_only=True)
    ident = eix.identity(a, db, args)
    hwm_open = eix.vm("VmHWM")
    q = eix.vrow(args.seed, 0, args.variant, True)["p_vec"]
    conv = getattr(a, "to_java_float_array", None)
    qv = conv(q) if conv is not None else q
    sql = "SELECT p_id FROM (SELECT expand(vectorNeighbors('Item[p_vec]', ?, ?)))"
    out = {}
    rec, info = jfr_start(args)
    STAGE = "engine"
    try:
        for k in (1, 2):
            t0 = T()
            rows = db.query("sql", sql, qv, 5).to_list()
            out["search%d_s" % k] = round(T() - t0, 4)
            out["search%d_ids" % k] = [r["p_id"] for r in rows]
    finally:
        STAGE = "harness"
        info = jfr_stop(rec, info, args)
    mem = memfields(args, hwm_open)
    db.close()
    return {"which": args.which, "query_conv": "to_java_float_array" if conv is not None else "python list", **out, **info, **ident}, mem


def ph_bytes(args):
    """No engine. gunzip the export, then gzip -6 the plain file with the CLI and with zlib, timed; bytes of text per float."""
    rd = Path(args.dir)
    os.chdir(rd)
    tgz = rd / "exports" / ("exp-%s.jsonl.tgz" % args.fromtag)
    plain = rd / ("plain-%s.jsonl" % args.fromtag)
    nul = open(os.devnull, "wb")
    t0 = T()
    with open(plain, "wb") as f:
        subprocess.run(["gzip", "-dc", str(tgz)], stdout=f, check=True)
    gunzip_s = T() - t0
    plain_bytes = os.path.getsize(plain)
    out = {"gunzip_s": round(gunzip_s, 3), "tgz_bytes": os.path.getsize(tgz), "plain_bytes": plain_bytes}
    if args.shape == "vec":
        with open(plain, "rb") as f:
            for line in f:
                if line.startswith(b'{"t":"v"'):
                    i = line.find(b'"p_vec":[')
                    j = line.find(b"]", i)
                    out["first_vec_text_bytes"] = j + 1 - (i + len(b'"p_vec":'))
                    out["first_vec_bytes_per_float"] = round(out["first_vec_text_bytes"] / eix.DIM, 4)
                    break
        out["floats"] = args.size * eix.DIM
    t0 = T()
    subprocess.run(["gzip", "-6", "-c", str(plain)], stdout=nul, check=True)
    out["gzip6_cli_s"] = round(T() - t0, 3)
    t0 = T()
    co = zlib.compressobj(6, zlib.DEFLATED, 31)
    comp = 0
    with open(plain, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            comp += len(co.compress(chunk))
    comp += len(co.flush())
    out["zlib6_s"] = round(time.perf_counter() - t0, 3)
    out["zlib6_bytes"] = comp
    t0 = T()
    subprocess.run(["gzip", "-dc", str(tgz)], stdout=nul, check=True)
    out["gunzip_to_null_s"] = round(T() - t0, 3)
    os.remove(plain)
    return {**out, "wheel_note": "no engine in this phase"}, eix.vm("VmHWM")


PHASES = {"gen": ph_gen, "digest": ph_digest, "scan": ph_scan, "export": ph_export, "import": ph_import, "mkidx": ph_mkidx, "search": ph_search,
          "bytes": ph_bytes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=sorted(PHASES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--wheel", default="none", choices=["native", "jvm", "none"])
    ap.add_argument("--shape", default="vec", choices=["graph", "vec"])
    ap.add_argument("--variant", default="mix", choices=["mix"])
    ap.add_argument("--size", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261111)
    ap.add_argument("--tag", default="")
    ap.add_argument("--which", default="src")
    ap.add_argument("--src", default="src")
    ap.add_argument("--dst", default="imp")
    ap.add_argument("--fromtag", default="")
    ap.add_argument("--expected", default="")
    ap.add_argument("--jfr", action="store_true")
    ap.add_argument("--jdk", default="external", choices=["external", "bundled"])
    ap.add_argument("--heap", default=os.environ.get("HEAP", ""))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    t_start = T()
    try:
        out, hwm_open = PHASES[args.phase](args)
        mem = hwm_open if isinstance(hwm_open, dict) else memfields(args, hwm_open)
        emit(args, ok=True, total_s=round(T() - t_start, 3), **out, **mem)
        return 0
    except BaseException as e:  # a failed engine call is a RESULT: record it and exit 1
        emit(args, ok=False, where=STAGE, error="%s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:600]), total_s=round(T() - t_start, 3),
             hwm_mib=round(eix.vm("VmHWM"), 1), rss_mib=round(eix.vm("VmRSS"), 1), hwm_phase=args.phase)
        return 1


if __name__ == "__main__":
    sys.exit(main())

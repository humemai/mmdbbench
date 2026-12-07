"""export-import-r3-20261112: one phase of the corrected R3 check (schema survives EXPORT then IMPORT), in ONE fresh process.

README.md has the question, the rules and what a PASS may claim. The generator, the loader, the base schema and the open/identity helpers are those of
repros/export-import-20261111/run.py, imported read-only (never copied or edited). Usage (run_all.sh builds the command):

  python -I r3.py PHASE --out OUT --wheel native|jvm --dir RD --shape doc|graph|vec --variant mix|fin --size N [--heap 2g]

  gen      create RD/src with the eix schema, load the eix data, then CREATE INDEX statements (NOTUNIQUE on p_long and p_dtms, UNIQUE on Link.e_k, and for
           shape vec an LSM_VECTOR cosine 768 on Item.p_vec), close.
  schema   --which src|imp|src_idx|src_type : open RD/<which> read-only, read the schema with THREE readers (see read_schema), count the records of every type.
  export   EXPORT DATABASE file://exp-sql.jsonl.tgz of RD/src, then read the `schema` line of the file (information).
  import   create RD/imp, IMPORT DATABASE of the export.
  mutate   --kind idx|type : copy RD/src to RD/src_<kind>; idx = DROP INDEX of the NOTUNIQUE index on p_long; type = DROP PROPERTY p_float then CREATE PROPERTY
           p_float DOUBLE (declared FLOAT before). The negative controls of rule R7.

Every phase appends ONE json line to OUT/rows.jsonl (also printed as `ROW ...`). Exit code 0 when the phase finished, 1 when it raised.
THE READERS. eix `schema_of` read `properties` and `indexes` of `SELECT FROM schema:types` and kept only the elements that are Python dicts
(run.py lines 258 and 259). On the JVM wheel those elements are the engine's own `ResultInternal` objects (to_dict goes through the bridge's typed
JSON, which hands a nested row over as a Java object: TypedRows.append falls to toSide for a Result), so every element was dropped without an
error and the description was empty. Here an element is read as a dict OR through `getProperty`, a second reader asks the engine for flat lists
(`properties.name AS pnames` ...), a third lists `SELECT FROM schema:indexes`, and the scorer refuses any reader that does not return the schema
this script declared (a schema with N types and M properties must report N and M).
"""
import argparse
import gzip
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path

STUDY = "export-import-r3-20261112"
EIX_DIR = Path("$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/export-import-20261111")
_spec = importlib.util.spec_from_file_location("eix_run", str(EIX_DIR / "run.py"))
eix = importlib.util.module_from_spec(_spec)
sys.modules["eix_run"] = eix
_spec.loader.exec_module(eix)
T = time.perf_counter
STAGE = "harness"
VEC_SQL = 'CREATE INDEX ON Item (p_vec) LSM_VECTOR METADATA {"dimensions": 768, "similarity": "COSINE"}'
CTL_IDX_PROP = "p_long"
CTL_TYPE_PROP = ("p_float", "DOUBLE")  # declared FLOAT in the eix schema


# ------------------------------------------------------------------------------------------------------------ the declared schema (a pure function)
def after_load_sql(shape):
    """The index statements run AFTER the load (the eix schema already holds the UNIQUE index on p_id, created before the load)."""
    m = eix.main_type(shape)
    out = ["CREATE INDEX ON %s (p_long) NOTUNIQUE" % m, "CREATE INDEX ON %s (p_dtms) NOTUNIQUE" % m]
    if shape == "vec":
        out.append(VEC_SQL)
    if shape != "doc":
        out.append("CREATE INDEX ON Link (e_k) UNIQUE")
    return out


def _canon_indexes(idx):
    return sorted(idx, key=json.dumps)


def declared_desc(shape):
    """What `make_schema` (eix) plus `after_load_sql` declare: types -> {kind, props [[name, TYPE]], indexes [[props, unique, INDEX_TYPE, extra]]}."""
    m = eix.main_type(shape)
    main_idx = [[["p_id"], True, "LSM_TREE", ""], [["p_long"], False, "LSM_TREE", ""], [["p_dtms"], False, "LSM_TREE", ""]]
    if shape == "vec":
        main_idx.append([["p_vec"], False, "LSM_VECTOR", "dims=768;sim=cosine"])
    out = {m: {"kind": "document" if shape == "doc" else "vertex", "props": sorted([n, t] for n, t in eix.vprops(shape)), "indexes": _canon_indexes(main_idx)}}
    if shape != "doc":
        out["Link"] = {"kind": "edge", "props": sorted([n, t] for n, t in eix.EPROPS), "indexes": [[["e_k"], True, "LSM_TREE", ""]]}
    return json.loads(json.dumps(out))


def declared_idxdefs(shape):
    """The same index definitions as the `schema:indexes` reader reports them: [typeName, props, unique, indexType]."""
    return sorted(json.dumps([t, ix[0], ix[1], ix[2]]) for t, d in declared_desc(shape).items() for ix in d["indexes"])


def counts_of(desc):
    """(types, properties, index definitions) of a description, or None when it is an error marker."""
    if not isinstance(desc, dict) or "__error__" in desc:
        return None
    return [len(desc), sum(len(d["props"]) for d in desc.values()), sum(len(d["indexes"]) for d in desc.values())]


# ------------------------------------------------------------------------------------------------------------ the readers
def _s(v):
    return None if v is None else str(v)


def _get(o, k):
    """One key of a nested schema element: a dict (native wheel), or the engine's Result object (JVM wheel: getProperty)."""
    if o is None:
        return None
    if isinstance(o, dict):
        return o.get(k)
    gp = getattr(o, "getProperty", None)
    return gp(k) if gp is not None else None


def _items(v):
    return [] if v is None else list(v)


def _extra(itype, dims, scoring):
    if itype != "LSM_VECTOR":
        return ""
    s = _s(scoring) or ""
    return "dims=%s;sim=%s" % (int(dims) if dims is not None else "?", "cosine" if "cosine" in s.lower() else s)


def _index_row(props, unique, itype, dims, scoring):
    t = _s(itype)
    return [[_s(x) for x in _items(props)], bool(unique) if unique is not None else False, t, _extra(t, dims, scoring)]


def read_nested(db):
    """`SELECT FROM schema:types`, nested elements read as dict or through getProperty."""
    out = {}
    for r in db.query("sql", "SELECT FROM schema:types"):
        d = r.to_dict()
        props = sorted([_s(_get(p, "name")), _s(_get(p, "type"))] for p in _items(d.get("properties")))
        idx = [_index_row(_get(ix, "properties"), _get(ix, "unique"), _get(ix, "type"), _get(ix, "dimensions"), _get(ix, "scoring")) for ix in _items(d.get("indexes"))]
        out[_s(d.get("name"))] = {"kind": _s(d.get("type")), "props": props, "indexes": _canon_indexes(list(map(json.loads, {json.dumps(i) for i in idx})))}
    return out


FLAT_Q = ("SELECT name AS tname, properties.name AS pnames, properties.type AS ptypes, indexes.type AS itypes, indexes.unique AS iuniq, "
          "indexes.properties AS iprops, indexes.dimensions AS idims, indexes.scoring AS iscore FROM schema:types")


def read_flat(db):
    """Flat lists projected by the engine (`properties.name AS pnames`): no nested element reaches Python."""
    kinds = {}
    for r in db.query("sql", "SELECT FROM schema:types"):
        d = r.to_dict()
        kinds[_s(d.get("name"))] = _s(d.get("type"))
    out = {}
    for r in db.query("sql", FLAT_Q):
        d = r.to_dict()
        name = _s(d.get("tname"))
        pn, pt = _items(d.get("pnames")), _items(d.get("ptypes"))
        if len(pn) != len(pt):
            raise RuntimeError("flat reader: %d property names and %d types for %s" % (len(pn), len(pt), name))
        itypes, iuniq, iprops, idims, iscore = (_items(d.get(k)) for k in ("itypes", "iuniq", "iprops", "idims", "iscore"))
        if not (len(itypes) == len(iuniq) == len(iprops) == len(idims) == len(iscore)):
            raise RuntimeError("flat reader: index lists of unequal length for %s" % name)
        idx = [_index_row(iprops[i], iuniq[i], itypes[i], idims[i], iscore[i]) for i in range(len(itypes))]
        out[name] = {"kind": kinds.get(name), "props": sorted([_s(n), _s(t)] for n, t in zip(pn, pt)),
                     "indexes": _canon_indexes(list(map(json.loads, {json.dumps(i) for i in idx})))}
    return out


def read_idxlist(db):
    """`SELECT FROM schema:indexes` (flat rows on both wheels; the profile study's smoke printed them): one definition per [type, props, unique, index type]
    (the listing holds a type index and one row per bucket index, so definitions are de-duplicated)."""
    defs = set()
    for r in db.query("sql", "SELECT FROM schema:indexes"):
        d = r.to_dict()
        props = d.get("properties")
        flat = [_s(x) for x in props[0]] if props else []
        defs.add(json.dumps([_s(d.get("typeName")), flat, bool(d.get("unique")), _s(d.get("indexType"))]))
    return sorted(defs)


READERS = (("nested", read_nested), ("flat", read_flat), ("idxlist", read_idxlist))


def read_schema(db):
    res = {}
    for name, fn in READERS:
        try:
            res[name] = fn(db)
        except Exception as e:  # a reader that raises is recorded, the others go on
            res[name] = {"__error__": "%s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:300])}
    return res


# ------------------------------------------------------------------------------------------------------------ rows
def emit(args, **kw):
    row = {"study": STUDY, "phase": args.phase, "wheel": args.wheel, "shape": args.shape, "variant": args.variant, "size": args.size, "rep": 1, "seed": args.seed,
           "which": args.which if args.phase == "schema" else None, "kind": args.kind if args.phase == "mutate" else None,
           "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    row.update(kw)
    line = json.dumps(row, default=str, sort_keys=True) + "\n"
    fd = os.open(os.path.join(args.out, "rows.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, line.encode())
    finally:
        os.close(fd)
    sys.stdout.write("ROW " + line)
    sys.stdout.flush()


def ident_of(a, db, args):
    info = eix.identity(a, db, args)
    if args.wheel == "jvm":
        try:
            import jpype
            info["java_home"] = str(jpype.JClass("java.lang.System").getProperty("java.home"))
        except Exception as e:  # noqa: BLE001
            info["java_home"] = "unknown(%s)" % type(e).__name__
    return info


def tag_of(args):
    return "%s-%d-%s-%s" % (args.wheel, args.size, args.shape, args.variant)


# ------------------------------------------------------------------------------------------------------------ phases
def ph_gen(args):
    global STAGE
    a = eix.import_arcadedb()
    rd = Path(args.dir)
    rd.mkdir(parents=True, exist_ok=True)
    os.chdir(rd)
    db = eix.open_db(a, str(rd / "src"), args, create=True)
    ident = ident_of(a, db, args)
    eix.make_schema(db, args.shape)
    STAGE = "engine"
    t0 = T()
    eix.load(db, args)
    t1 = T()
    index_s = []
    for sql in after_load_sql(args.shape):
        t = T()
        db.command("sql", sql)
        index_s.append([sql[:60], round(T() - t, 3)])
    t2 = T()
    db.close()
    t3 = T()
    STAGE = "harness"
    return {"load_s": round(t1 - t0, 3), "index_s": index_s, "index_total_s": round(t2 - t1, 3), "close_s": round(t3 - t2, 3), "db_bytes": eix.du(rd / "src"), **ident}


def ph_schema(args):
    a = eix.import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    db = eix.open_db(a, str(rd / args.which), args, read_only=True)
    ident = ident_of(a, db, args)
    t0 = T()
    res = read_schema(db)
    wall = T() - t0
    counts = {}
    if args.which in ("src", "imp"):
        for typ in eix.declared_of(args.shape):
            counts[typ] = int(db.query("sql", "SELECT count(*) AS n FROM %s" % typ).to_list()[0]["n"])
    db.close()
    summary = {k: counts_of(v) if k != "idxlist" else (None if isinstance(v, dict) else len(v)) for k, v in res.items()}
    os.makedirs(os.path.join(args.out, "digests"), exist_ok=True)
    name = "%s-%s" % (tag_of(args), args.which)
    with open(os.path.join(args.out, "digests", name + ".json"), "w") as f:
        json.dump({"tag": name, "which": args.which, "schema": res, "counts": counts, "reader_counts": summary}, f, sort_keys=True)
    return {"wall_s": round(wall, 4), "counts": counts, "reader_counts": summary, **ident}


def schema_line_of(path):
    """The `schema` line of the export (information): the first lines of the gzip stream."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for _ in range(8):
            line = f.readline()
            if not line:
                break
            if line.startswith('{"t":"schema"') or '"t":"schema"' in line[:40]:
                return line
    return None


def ph_export(args):
    global STAGE
    a = eix.import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    db = eix.open_db(a, str(rd / "src"), args)
    ident = ident_of(a, db, args)
    STAGE = "engine"
    t0 = T()
    stats = db.command("sql", "EXPORT DATABASE file://exp-sql.jsonl.tgz").one().to_dict()
    wall = T() - t0
    STAGE = "harness"
    db.close()
    path = rd / "exports" / "exp-sql.jsonl.tgz"
    info = {"schema_line_found": False}
    try:
        line = schema_line_of(path)
        if line is not None:
            info["schema_line_found"] = True
            info["schema_line_bytes"] = len(line)
            info["schema_line_has_lsm_vector"] = "LSM_VECTOR" in line
            try:
                c = json.loads(line)["c"]
                types = c.get("types", {})
                info["schema_line_types"] = len(types)
                info["schema_line_index_entries"] = sum(len(t.get("indexes", {})) for t in types.values() if isinstance(t, dict))
            except Exception as e:  # noqa: BLE001
                info["schema_line_parse"] = "%s: %s" % (type(e).__name__, str(e)[:100])
            os.makedirs(os.path.join(args.out, "digests"), exist_ok=True)
            with open(os.path.join(args.out, "digests", tag_of(args) + "-exportschema.json"), "w") as f:
                f.write(line)
    except Exception as e:  # noqa: BLE001  (information only, never a verdict)
        info["schema_line_error"] = "%s: %s" % (type(e).__name__, str(e)[:100])
    return {"wall_s": round(wall, 4), "file_bytes": os.path.getsize(path), "stats": stats, "path": str(path), **info, **ident}


def ph_import(args):
    global STAGE
    a = eix.import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    src = rd / "exports" / "exp-sql.jsonl.tgz"
    if not src.exists():
        raise FileNotFoundError("no sql export to import: %s" % src)
    db = eix.open_db(a, str(rd / "imp"), args, create=True)
    ident = ident_of(a, db, args)
    STAGE = "engine"
    t0 = T()
    try:
        row = db.command("sql", "IMPORT DATABASE %s" % src.resolve().as_uri()).one().to_dict()
    finally:
        wall = T() - t0
        STAGE = "harness"
    db.close()
    return {"wall_s": round(wall, 4), "stats": row, "db_bytes": eix.du(rd / "imp"), **ident}


def ph_mutate(args):
    a = eix.import_arcadedb()
    rd = Path(args.dir)
    os.chdir(rd)
    dst = rd / ("src_" + args.kind)
    shutil.copytree(rd / "src", dst)
    db = eix.open_db(a, str(dst), args)
    ident = ident_of(a, db, args)
    main = eix.main_type(args.shape)
    if args.kind == "idx":
        what = "DROP INDEX `%s[%s]`" % (main, CTL_IDX_PROP)
        db.command("sql", what)
    else:
        what = "DROP PROPERTY %s.%s; CREATE PROPERTY %s.%s %s" % (main, CTL_TYPE_PROP[0], main, CTL_TYPE_PROP[0], CTL_TYPE_PROP[1])
        db.command("sql", "DROP PROPERTY %s.%s" % (main, CTL_TYPE_PROP[0]))
        db.command("sql", "CREATE PROPERTY %s.%s %s" % (main, CTL_TYPE_PROP[0], CTL_TYPE_PROP[1]))
    db.close()
    return {"mutation": what, **ident}


PHASES = {"gen": ph_gen, "schema": ph_schema, "export": ph_export, "import": ph_import, "mutate": ph_mutate}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=sorted(PHASES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--dir", default=None)
    ap.add_argument("--wheel", default="none", choices=["native", "jvm", "none"])
    ap.add_argument("--shape", default="graph", choices=["doc", "graph", "vec"])
    ap.add_argument("--variant", default="mix", choices=["mix", "fin"])
    ap.add_argument("--size", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261111)
    ap.add_argument("--which", default="src", choices=["src", "imp", "src_idx", "src_type"])
    ap.add_argument("--kind", default="idx", choices=["idx", "type"])
    ap.add_argument("--heap", default=os.environ.get("HEAP", ""))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    t_start = T()
    try:
        out = PHASES[args.phase](args)
        emit(args, ok=True, total_s=round(T() - t_start, 3), hwm_mib=round(eix.vm("VmHWM"), 1), rss_mib=round(eix.vm("VmRSS"), 1), **out)
        return 0
    except BaseException as e:  # a failed phase is a RESULT: record it and exit 1
        emit(args, ok=False, where=STAGE, error="%s: %s" % (type(e).__name__, str(e).replace("\n", " ")[:600]), total_s=round(T() - t_start, 3),
             hwm_mib=round(eix.vm("VmHWM"), 1))
        return 1


if __name__ == "__main__":
    sys.exit(main())

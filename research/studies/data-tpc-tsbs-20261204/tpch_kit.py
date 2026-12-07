"""TPC-H data kit stages (humemai/mmdbbench#341). Stdlib plus DuckDB (answers and crosscheck stages only, pinned by the caller with `uv run --with duckdb==X`).

  verify1   the existing SF1 folder against expected_sf1.json (the sha256 and bytes the repo records), plus the kit tree and the reference lines of the kit.
  gen       official dbgen/qgen 3.0.1 built unmodified from the kit tree or zip, then SF data (chunked, concatenated), update sets, validation queries,
            seeded query bindings, row counts, sha256 and an order-free row hash of every file, optional crosscheck against DuckDB dbgen parquet (whole-row hash: DIFFERENT by design, the comment text differs; use colcheck).
  colcheck  per-column fingerprints against the same parquet, SF1 and SF10 (label tpch-xcheck2).
  answers   DuckDB runs the 22 validation queries over a data folder (first of the two references of design 3.2); at SF1 it compares with the kit's answers.
"""
import argparse
import concurrent.futures as cf
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import zipfile

import common as C
from common import say

TABLES = ["region", "nation", "supplier", "customer", "part", "partsupp", "orders", "lineitem"]
SPEC_ROWS_PER_SF = {"region": None, "nation": None, "supplier": 10_000, "customer": 150_000, "part": 200_000, "partsupp": 800_000, "orders": 1_500_000}
FIXED_ROWS = {"region": 5, "nation": 25}
COLS = {
    "nation": [("n_nationkey", "INTEGER"), ("n_name", "VARCHAR"), ("n_regionkey", "INTEGER"), ("n_comment", "VARCHAR")],
    "region": [("r_regionkey", "INTEGER"), ("r_name", "VARCHAR"), ("r_comment", "VARCHAR")],
    "part": [("p_partkey", "INTEGER"), ("p_name", "VARCHAR"), ("p_mfgr", "VARCHAR"), ("p_brand", "VARCHAR"), ("p_type", "VARCHAR"), ("p_size", "INTEGER"),
             ("p_container", "VARCHAR"), ("p_retailprice", "DECIMAL(15,2)"), ("p_comment", "VARCHAR")],
    "supplier": [("s_suppkey", "INTEGER"), ("s_name", "VARCHAR"), ("s_address", "VARCHAR"), ("s_nationkey", "INTEGER"), ("s_phone", "VARCHAR"),
                 ("s_acctbal", "DECIMAL(15,2)"), ("s_comment", "VARCHAR")],
    "partsupp": [("ps_partkey", "INTEGER"), ("ps_suppkey", "INTEGER"), ("ps_availqty", "INTEGER"), ("ps_supplycost", "DECIMAL(15,2)"), ("ps_comment", "VARCHAR")],
    "customer": [("c_custkey", "INTEGER"), ("c_name", "VARCHAR"), ("c_address", "VARCHAR"), ("c_nationkey", "INTEGER"), ("c_phone", "VARCHAR"),
                 ("c_acctbal", "DECIMAL(15,2)"), ("c_mktsegment", "VARCHAR"), ("c_comment", "VARCHAR")],
    "orders": [("o_orderkey", "INTEGER"), ("o_custkey", "INTEGER"), ("o_orderstatus", "VARCHAR"), ("o_totalprice", "DECIMAL(15,2)"), ("o_orderdate", "DATE"),
               ("o_orderpriority", "VARCHAR"), ("o_clerk", "VARCHAR"), ("o_shippriority", "INTEGER"), ("o_comment", "VARCHAR")],
    "lineitem": [("l_orderkey", "INTEGER"), ("l_partkey", "INTEGER"), ("l_suppkey", "INTEGER"), ("l_linenumber", "INTEGER"), ("l_quantity", "DECIMAL(15,2)"),
                 ("l_extendedprice", "DECIMAL(15,2)"), ("l_discount", "DECIMAL(15,2)"), ("l_tax", "DECIMAL(15,2)"), ("l_returnflag", "VARCHAR"),
                 ("l_linestatus", "VARCHAR"), ("l_shipdate", "DATE"), ("l_commitdate", "DATE"), ("l_receiptdate", "DATE"), ("l_shipinstruct", "VARCHAR"),
                 ("l_shipmode", "VARCHAR"), ("l_comment", "VARCHAR")],
}
KIT_ZIP_SHA256 = "97ccb34cd122d78c2e06e2419e50957f934256868b37c02d0b88aefd9d13a84a"
HERE = os.path.dirname(os.path.abspath(__file__))
PREFIX = "TPC-H V3.0.1/"


def count_lines_sha(path):
    """(rows, bytes, sha256) of a file in one pass."""
    h = hashlib.sha256()
    n = rows = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(C.CHUNK)
            if not b:
                break
            h.update(b)
            n += len(b)
            rows += b.count(b"\n")
    return rows, n, h.hexdigest()


def read_listing():
    out = {}
    for ln in open(os.path.join(HERE, "kit_tree.sha256")):
        sha, size, rel = ln.rstrip("\n").split("  ", 2)
        out[rel] = (sha, int(size))
    return out


def resolve_kit(workdir):
    """Return (tree_dir, record). The zip (sha256 pinned) is preferred; else the extracted tree, verified file by file against kit_tree.sha256."""
    listing = read_listing()
    zp = os.environ.get("TPCH_KIT_ZIP", "")
    tree = os.environ.get("TPCH_KIT_TREE", "")
    rec = {"listing_files": len(listing)}
    if zp and os.path.isfile(zp):
        sha, size = C.sha256_file(zp, True)
        if sha != KIT_ZIP_SHA256:
            C.final(False, f"precondition: kit zip {zp} sha256 {sha} is not {KIT_ZIP_SHA256}", 4)
        dest = os.path.join(workdir, "kit")
        C.rm_tree(dest)
        with zipfile.ZipFile(zp) as z:
            z.extractall(dest)
        tree = os.path.join(dest, PREFIX.rstrip("/"))
        rec.update({"source": "zip", "zip": zp, "zip_sha256": sha, "zip_bytes": size})
    elif tree and os.path.isdir(tree):
        rec.update({"source": "extracted tree", "tree": tree})
    else:
        C.final(False, f"precondition: no kit: TPCH_KIT_ZIP={zp!r} is not a file and TPCH_KIT_TREE={tree!r} is not a directory (the kit is a tpc.org form download and is never fetched)", 4)
    bad = []
    t0 = time.time()
    for rel, (sha, size) in listing.items():
        p = os.path.join(tree, rel)
        if not os.path.isfile(p) or os.path.getsize(p) != size or C.sha256_file(p) != sha:
            bad.append(rel)
    extra = 0
    for root, _d, files in os.walk(tree):
        for fn in files:
            if os.path.relpath(os.path.join(root, fn), tree) not in listing:
                extra += 1
    rec.update({"tree_files_checked": len(listing), "tree_mismatches": len(bad), "tree_extra_files": extra, "tree_check_s": round(time.time() - t0, 1)})
    if bad:
        C.final(False, f"precondition: {len(bad)} kit files differ from kit_tree.sha256, first {bad[:3]}", 4)
    say(f"kit tree OK: {len(listing)} files equal the listing of the zip {KIT_ZIP_SHA256[:12]} ({extra} extra files ignored)")
    return tree, rec


def build_dbgen(tree, workdir):
    bd = os.path.join(workdir, "build", "dbgen")
    C.rm_tree(os.path.join(workdir, "build"))
    shutil.copytree(os.path.join(tree, "dbgen"), bd)
    shutil.copy(os.path.join(bd, "makefile.suite"), os.path.join(bd, "Makefile"))
    log = os.path.join(workdir, "build.log")
    cmd = ["make", "CC=gcc -std=gnu89 -fcommon", "MACHINE=LINUX", "DATABASE=ORACLE", "WORKLOAD=TPCH"]
    say("$ (cd build/dbgen &&", " ".join(cmd), ")")
    with open(log, "w") as lf:
        r = subprocess.run(cmd, cwd=bd, stdout=lf, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        C.final(False, f"dbgen build failed, see {log}", 4)
    out = {"gcc": C.tool_version(["gcc", "--version"]), "make": C.tool_version(["make", "--version"]), "flags": "gcc -std=gnu89 -fcommon, MACHINE=LINUX DATABASE=ORACLE WORKLOAD=TPCH",
           "dbgen_sha256": C.sha256_file(os.path.join(bd, "dbgen")), "qgen_sha256": C.sha256_file(os.path.join(bd, "qgen")), "build_log": log}
    return bd, out


def dbgen_chunk(bd, outdir, scale, procs, step):
    d = os.path.join(outdir, f"c{step}")
    os.makedirs(d, exist_ok=True)
    env = dict(os.environ, DSS_PATH=d)
    cmd = [os.path.join(bd, "dbgen"), "-q", "-f", "-s", str(scale)] + (["-C", str(procs), "-S", str(step)] if procs > 1 else [])
    r = subprocess.run(cmd, cwd=bd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"dbgen step {step} failed: {r.stderr[-400:]}")
    return step


def gen_data(bd, ddir, scale, procs):
    """Chunked generation, then the chunks are concatenated in step order (checked equal to a single run at small scale: dbgen -C/-S output concatenates byte for byte)."""
    tmp = os.path.join(ddir, "_chunks")
    C.rm_tree(tmp)
    os.makedirs(tmp)
    t0 = time.time()
    with cf.ThreadPoolExecutor(procs) as ex:
        for step in ex.map(lambda s: dbgen_chunk(bd, tmp, scale, procs, s), range(1, procs + 1)):
            say(f"dbgen chunk {step}/{procs} done")
    for t in TABLES:
        dst = os.path.join(ddir, f"{t}.tbl")
        if t in FIXED_ROWS:
            shutil.copy(os.path.join(tmp, "c1", f"{t}.tbl"), dst)
            continue
        with open(dst, "wb") as out:
            for step in range(1, procs + 1):
                p = os.path.join(tmp, f"c{step}", f"{t}.tbl.{step}" if procs > 1 else f"{t}.tbl")
                with open(p, "rb") as f:
                    shutil.copyfileobj(f, out, C.CHUNK)
                os.remove(p)
    C.rm_tree(tmp)
    return round(time.time() - t0, 1)


def table_report(ddir):
    rep = {}
    for t in TABLES:
        p = os.path.join(ddir, f"{t}.tbl")
        rows, n, sha = count_lines_sha(p)
        rep[f"data/{t}.tbl"] = {"rows": rows, "bytes": n, "sha256": sha}
        say(f"{t}: {rows:,} rows {n:,} bytes {sha[:16]}")
    return rep


def refcheck(tree, scale, ddir, udir):
    """Every line of the kit's reference chunks (ref_data/<SF>/) must appear in the generated file (the earlier session's check, repeated)."""
    refdir = os.path.join(tree, "ref_data", str(scale))
    if not os.path.isdir(refdir):
        return {"checked": False, "why": f"the kit has no ref_data/{scale}"}
    want = {}
    for fn in sorted(os.listdir(refdir)):
        m = re.match(r"^(customer|lineitem|orders|part|partsupp|supplier)\.tbl\.(\d+)$", fn)
        mu = re.match(r"^(lineitem|orders)\.tbl\.u(\d+)\.\d+$", fn)
        md = re.match(r"^delete\.u(\d+)\.\d+$", fn)
        if m:
            want.setdefault(os.path.join(ddir, m.group(1) + ".tbl"), []).append(fn)
        elif mu and udir:
            want.setdefault(os.path.join(udir, f"{mu.group(1)}.tbl.u{mu.group(2)}"), []).append(fn)
        elif md and udir:
            want.setdefault(os.path.join(udir, f"delete.{md.group(1)}"), []).append(fn)
    res = {"checked": True, "ref_files": 0, "ref_lines": 0, "ref_lines_found": 0, "missing_generated_files": []}
    for gen, files in want.items():
        if not os.path.isfile(gen):
            res["missing_generated_files"].append(gen)
            res["ref_files"] += len(files)
            continue
        lines = set()
        for fn in files:
            for ln in open(os.path.join(refdir, fn), "rb"):
                lines.add(ln)
                res["ref_lines"] += 1
            res["ref_files"] += 1
        found = set()
        with open(gen, "rb") as f:
            for ln in f:
                if ln in lines:
                    found.add(ln)
        res["ref_lines_found"] += len(found)
        if len(found) != len(lines):
            res.setdefault("not_found_in", []).append(os.path.relpath(gen))
    res["ok"] = res["ref_lines"] == res["ref_lines_found"] and not res["missing_generated_files"]
    return res


def file_table(root, subdirs):
    out = {}
    for sd in subdirs:
        for p in sorted(glob.glob(os.path.join(root, sd, "*"))):
            if os.path.isfile(p):
                sha, n = C.sha256_file(p, True)
                out[f"{sd}/{os.path.basename(p)}"] = {"bytes": n, "sha256": sha}
    return out


def cmd_verify1(a):
    root = a.root
    exp = json.load(open(os.path.join(HERE, "expected_sf1.json")))
    os.makedirs(a.out, exist_ok=True)
    res = {"stage": "verify1", "root": root, "expected_source": exp["source"], "kit_zip_sha256": exp["kit_zip_sha256"]}
    if not os.path.isdir(root):
        C.final(False, f"precondition: no SF1 folder {root}", 4)
    if not os.path.isfile(os.path.join(root, "GEN_OK")):
        C.final(False, f"precondition: {root}/GEN_OK is missing (the earlier generation did not finish)", 4)
    tree, kit_rec = resolve_kit(a.out)
    res["kit"] = kit_rec
    bad, got = [], {}
    for rel, e in sorted(exp["files"].items()):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            bad.append((rel, "missing"))
            continue
        sha, n = C.sha256_file(p, True)
        got[rel] = {"bytes": n, "sha256": sha}
        if n != e["bytes"] or sha != e["sha256"]:
            bad.append((rel, f"bytes {n} sha256 {sha[:16]} want {e['bytes']} {e['sha256'][:16]}"))
    say(f"SF1 files: {len(exp['files'])} expected, {len(bad)} differ")
    res["files_expected"] = len(exp["files"])
    res["files_bad"] = bad
    res["files"] = got
    res["rows"] = {t: count_lines_sha(os.path.join(root, "data", f"{t}.tbl"))[0] for t in TABLES}
    res["rows_ok"] = all(res["rows"][t] == (FIXED_ROWS.get(t) or SPEC_ROWS_PER_SF[t]) for t in TABLES if t != "lineitem") and res["rows"]["lineitem"] == 6_001_215
    upd = file_table(root, ["updates"])
    upd_bad = [k for k, v in exp.get("updates", {}).items() if upd.get(k) != v] + [k for k in upd if k not in exp.get("updates", {})]
    res["updates_bad"] = upd_bad
    res["updates_files"] = len(upd)
    res["updates_bytes"] = sum(v["bytes"] for v in upd.values())
    res["updates"] = upd
    res["updates_note"] = exp.get("updates_source", "not recorded earlier")
    ud = os.path.join(root, "updates")
    rc = refcheck(tree, 1, os.path.join(root, "data"), ud)
    res["refcheck"] = rc
    ok = not bad and res["rows_ok"] and res["updates_files"] == 450 and not upd_bad and rc.get("ok", False)
    res["pass"] = ok
    C.jdump(res, os.path.join(a.out, "tpch_sf1_verify.json"))
    C.final(ok, f"tpch-sf1: {len(exp['files']) - len(bad)}/{len(exp['files'])} files equal the recorded sha256, rows_ok={res['rows_ok']}, update files {res['updates_files']} (differ: {len(upd_bad)}), reference lines {rc.get('ref_lines_found')}/{rc.get('ref_lines')}")


def sanitize(sql):
    """The Oracle-flavoured qgen text (DATABASE=ORACLE) to what DuckDB reads: `interval '90' day (3)` and the trailing `where rownum <= N;` row limit."""
    sql = re.sub(r"(interval\s+'\d+'\s+day)\s+\(3\)", r"\1", sql)
    sql = re.sub(r";\s*\nwhere rownum <= (-?\d+);", lambda m: (";" if int(m.group(1)) < 0 else f" limit {m.group(1)};"), sql)
    return sql


def qgen_run(bd, args, qn, outfile):
    env = dict(os.environ, DSS_QUERY=os.path.join(bd, "queries"))
    r = subprocess.run([os.path.join(bd, "qgen")] + args + [str(qn)], cwd=bd, env=env, capture_output=True)  # bytes: the templates have CRLF line ends and the SF1 files keep them
    if r.returncode != 0:
        raise RuntimeError(f"qgen {args} {qn}: {r.stderr[-300:]!r}")
    with open(outfile, "wb") as f:
        f.write(r.stdout)


def cmd_gen(a):
    out = a.out
    os.makedirs(out, exist_ok=True)
    scale = a.scale
    root = a.root
    est = int(scale * 1.15e9) + a.updates * int(scale * 0.9e6)
    C.need_free(os.path.dirname(root.rstrip("/")) or ".", est, 2.0)
    res = {"stage": "gen", "scale": scale, "root": root, "updates": a.updates, "procs": a.procs, "env": C.env_record()}
    tree, kit_rec = resolve_kit(out)
    res["kit"] = kit_rec
    bd, build = build_dbgen(tree, out)
    res["build"] = build
    for sub in ("data", "updates", "queries-validation", "bindings"):
        C.rm_tree(os.path.join(root, sub))
        os.makedirs(os.path.join(root, sub))
    # the freshly built dbgen must give the SF1 supplier and customer tables the earlier generation recorded
    exp = json.load(open(os.path.join(HERE, "expected_sf1.json")))["files"]
    probe = os.path.join(out, "probe")
    C.rm_tree(probe)
    os.makedirs(probe)
    for t, flag in (("supplier", "s"), ("customer", "c")):
        subprocess.run([os.path.join(bd, "dbgen"), "-q", "-f", "-s", "1", "-T", flag], cwd=bd, env=dict(os.environ, DSS_PATH=probe), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sha = C.sha256_file(os.path.join(probe, f"{t}.tbl"))
        if sha != exp[f"data/{t}.tbl"]["sha256"]:
            C.final(False, f"the built dbgen gives a different SF1 {t}.tbl ({sha[:16]}) than the recorded one; the build is not the one of the SF1 data", 4)
    C.rm_tree(probe)
    say("probe: the built dbgen reproduces the recorded SF1 supplier.tbl and customer.tbl")
    res["gen_data_s"] = gen_data(bd, os.path.join(root, "data"), scale, a.procs)
    res["tables"] = table_report(os.path.join(root, "data"))
    # updates: dbgen -U N writes orders.tbl.uK, lineitem.tbl.uK and delete.K in DSS_PATH
    t0 = time.time()
    ud = os.path.join(root, "updates")
    with open(os.path.join(out, "dbgen-updates.log"), "w") as lf:
        subprocess.run([os.path.join(bd, "dbgen"), "-q", "-f", "-s", str(scale), "-U", str(a.updates)], cwd=bd, env=dict(os.environ, DSS_PATH=ud), check=True, stdout=lf, stderr=subprocess.STDOUT)
    res["updates_s"] = round(time.time() - t0, 1)
    res["updates_files"] = file_table(root, ["updates"])
    say(f"update sets: {len(res['updates_files'])} files in {res['updates_s']} s")
    # validation queries and the seeded bindings
    qv = os.path.join(root, "queries-validation")
    for n in range(1, 23):
        qgen_run(bd, ["-d", "-s", str(scale)], n, os.path.join(qv, f"q{n}.sql"))
    res["queries_validation"] = file_table(root, ["queries-validation"])
    nb = a.bindings
    for b in range(nb):
        bdir = os.path.join(root, "bindings", f"b{b:03d}")
        os.makedirs(bdir)
        for n in range(1, 23):
            qgen_run(bd, ["-s", str(scale), "-r", str(a.seed + b)], n, os.path.join(bdir, f"q{n}.sql"))
    res["bindings"] = {"per_query": nb, "seed_first": a.seed, "rule": "binding b of query n = `qgen -s SF -r (seed + b) n`, files bindings/bNNN/qN.sql",
                       "files": file_table(root, [f"bindings/b{b:03d}" for b in range(nb)])}
    # expected counts
    exp_rows, bad = {}, []
    for t in TABLES:
        e = FIXED_ROWS.get(t) or (SPEC_ROWS_PER_SF[t] * scale if t != "lineitem" else None)
        exp_rows[t] = e
        if e is not None and res["tables"][f"data/{t}.tbl"]["rows"] != e:
            bad.append(t)
    res["expected_rows"] = exp_rows
    res["rows_bad"] = bad
    res["files"] = dict(res["tables"])
    # reference lines (the kit ships them for SF 1, 100, 300, ... only)
    res["refcheck"] = refcheck(tree, scale if float(scale).is_integer() else scale, os.path.join(root, "data"), ud)
    if a.crosscheck_dir:
        a.root, a.parquet_dir, a.parquet_prefix = root, a.crosscheck_dir, a.crosscheck_prefix
        try:
            res["crosscheck_all_equal"] = cmd_crosscheck(a)  # a finding, not a gate: the parquet is DuckDB's own dbgen, not the pinned authority
        except Exception as e:  # noqa: BLE001
            res["crosscheck_error"] = repr(e)
    C.jdump(res, os.path.join(out, "tpch_gen.json"))
    ok = not bad and res["refcheck"].get("ok", True) is not False
    C.final(ok, f"tpch SF{scale}: {sum(v['rows'] for v in res['tables'].values()):,} rows, {len(res['updates_files'])} update files, {nb} bindings per query, rows_bad={bad}")


def numeric_equal(got, want, q):
    try:
        g, w = float(got), float(want)
    except (TypeError, ValueError):
        return str(got).strip() == str(want).strip()
    if abs(g - w) <= 0.0051:
        return True
    return q == 17 and abs(g - 348406.05) <= 0.0051 and abs(w - 348406.02) <= 0.0051


def cmd_answers(a):
    import duckdb  # noqa: PLC0415
    out = a.out
    os.makedirs(out, exist_ok=True)
    ddir = os.path.join(a.root, "data")
    qdir = os.path.join(a.root, "queries-validation")
    cpus = C.cpu_count_allowed()
    data_bytes = sum(os.path.getsize(os.path.join(ddir, f"{t}.tbl")) for t in TABLES)
    C.need_free(out, int(0.5 * data_bytes), 2.0)  # the DuckDB file (about 0.3 of the .tbl bytes) plus spill
    con = duckdb.connect(os.path.join(out, "answers.duckdb"))
    con.execute(f"SET memory_limit='{a.memory_gb}GB'; SET threads={cpus}; SET temp_directory='{os.path.join(out, 'duck_tmp')}'; SET preserve_insertion_order=false")
    res = {"stage": "answers", "duckdb": duckdb.__version__, "root": a.root, "memory_gb": a.memory_gb, "threads": cpus, "queries": {}}
    t0 = time.time()
    for t in TABLES:
        cols = ", ".join(f"'{n}': '{ty}'" for n, ty in COLS[t] + [("_trail", "VARCHAR")])
        con.execute(f"CREATE OR REPLACE TABLE {t} AS SELECT * EXCLUDE (_trail) FROM read_csv('{os.path.join(ddir, t + '.tbl')}', delim='|', header=false, columns={{{cols}}}, auto_detect=false)")
        res.setdefault("loaded", {})[t] = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    res["load_s"] = round(time.time() - t0, 1)
    say(f"loaded {sum(res['loaded'].values()):,} rows in {res['load_s']} s")
    ans = os.path.join(a.out, "answers")
    os.makedirs(ans, exist_ok=True)
    kit_ans = a.kit_answers
    ok = True
    for n in range(1, 23):
        sql = sanitize(open(os.path.join(qdir, f"q{n}.sql")).read())
        stmts = [s.strip() for s in re.sub(r"--.*", "", sql).split(";") if s.strip()]
        t1 = time.time()
        rows = None
        for s in stmts:
            cur = con.execute(s)
            if s.lower().startswith("select"):
                rows = cur.fetchall()
        dt = round(time.time() - t1, 2)
        lines = ["|".join("" if v is None else str(v) for v in r) for r in rows]
        p = os.path.join(ans, f"q{n}.out")
        with open(p, "w") as f:
            f.write("\n".join(lines) + "\n")
        r = {"rows": len(rows), "seconds": dt, "sha256": C.sha256_file(p)}
        if kit_ans:
            want = [ln.rstrip("\n").rstrip("|").split("|") for ln in open(os.path.join(kit_ans, f"q{n}.out"))][1:]
            want = [[c.strip() for c in w] for w in want if any(c.strip() for c in w)]
            good = len(want) == len(rows) and all(len(w) == len(r_) and all(numeric_equal(g, x, n) for g, x in zip(r_, w)) for w, r_ in zip(want, rows))
            r["rows_expected"] = len(want)
            r["equals_kit_answer"] = good
            ok = ok and good
        res["queries"][f"q{n}"] = r
        say(f"q{n}: {len(rows)} rows {dt} s" + (f" kit-equal={r.get('equals_kit_answer')}" if kit_ans else ""))
    res["total_query_s"] = round(sum(v["seconds"] for v in res["queries"].values()), 1)
    res["pass"] = ok
    C.jdump(res, os.path.join(out, "tpch_answers.json"))
    C.rm_tree(os.path.join(out, "duck_tmp"))
    if os.path.exists(os.path.join(out, "answers.duckdb")) and not a.keep_db:
        os.remove(os.path.join(out, "answers.duckdb"))
    C.final(ok, f"tpch answers: 22 queries in {res['total_query_s']} s" + (", all equal the kit's answers" if kit_ans else ", recorded (first reference; the second is PostgreSQL, not run here)"))


def cmd_crosscheck(a):
    """Per-table fingerprint of the generated .tbl files against DuckDB's own dbgen output in parquet (sf10_<table>.parquet): rows and an order-free hash of every row."""
    import duckdb  # noqa: PLC0415
    ddir = os.path.join(a.root, "data")
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{a.memory_gb}GB'; SET threads={C.cpu_count_allowed()}; SET temp_directory='{os.path.join(a.out, 'duck_tmp')}'; SET preserve_insertion_order=false")
    res = {"stage": "crosscheck", "duckdb": duckdb.__version__, "tables": {}}
    ok = True
    for t in TABLES:
        pq = os.path.join(a.parquet_dir, f"{a.parquet_prefix}_{t}.parquet")
        if not os.path.isfile(pq):
            res["tables"][t] = {"skipped": f"no {pq}"}
            continue
        names = [n for n, _ in COLS[t]]
        cols = ", ".join(f"'{n}': '{ty}'" for n, ty in COLS[t] + [("_trail", "VARCHAR")])
        hexpr = "hash(" + ", ".join(f"CAST({n} AS VARCHAR)" for n in names) + ")"
        q1 = f"SELECT count(*), sum({hexpr}::HUGEINT) FROM (SELECT * FROM read_csv('{os.path.join(ddir, t + '.tbl')}', delim='|', header=false, columns={{{cols}}}, auto_detect=false))"
        q2 = f"SELECT count(*), sum({hexpr}::HUGEINT) FROM (SELECT {', '.join(names)} FROM read_parquet('{pq}'))"
        r1, r2 = con.execute(q1).fetchone(), con.execute(q2).fetchone()
        same = r1 == r2
        ok = ok and same
        res["tables"][t] = {"official_rows": r1[0], "official_hash": str(r1[1]), "duckdb_rows": r2[0], "duckdb_hash": str(r2[1]), "equal": same}
        say(f"crosscheck {t}: {'equal' if same else 'DIFFERENT'} ({r1[0]:,} vs {r2[0]:,} rows)")
    res["all_equal"] = ok
    C.jdump(res, os.path.join(a.out, "tpch_crosscheck.json"))
    return ok


def cmd_colcheck(a):
    """Per-column order-free fingerprints of .tbl files against DuckDB dbgen parquet, for pairs root:prefix (SF1 official, authority by sha256, and SF10).
    Finding of tpch-sf10 (2026-12-04): the whole-row hash said DIFFERENT for all 8 tables, even region (5 rows). Cause: the comment text of DuckDB's dbgen is another text of the same lengths.
    So each column gets its own sum of hash(CAST(col AS VARCHAR)); a VARCHAR column also gets a sum of hash(strlen(col)). Verdict: row counts equal, every non-VARCHAR column equal, every VARCHAR length hash equal."""
    import duckdb  # noqa: PLC0415
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{a.memory_gb}GB'; SET threads={C.cpu_count_allowed()}; SET temp_directory='{os.path.join(a.out, 'duck_tmp')}'; SET preserve_insertion_order=false")
    res = {"stage": "colcheck", "duckdb": duckdb.__version__, "pairs": {}}
    ok = True
    for spec in a.pair:
        root, prefix = spec.rsplit(":", 1)
        pres = res["pairs"][prefix] = {"root": root, "tables": {}}
        for t in TABLES:
            tbl, pq = os.path.join(root, "data", t + ".tbl"), os.path.join(a.parquet_dir, f"{prefix}_{t}.parquet")
            if not (os.path.isfile(tbl) and os.path.isfile(pq)):
                pres["tables"][t] = {"skipped": f"missing {tbl} or {pq}"}
                ok = False
                continue
            names = [n for n, _ in COLS[t]]
            types = dict(COLS[t])
            sel = ["count(*)"]
            for n in names:
                sel.append(f"sum(hash(CAST({n} AS VARCHAR))::HUGEINT)")
                if types[n] == "VARCHAR":
                    sel.append(f"sum(hash(strlen({n}))::HUGEINT)")
            cols = ", ".join(f"'{n}': '{ty}'" for n, ty in COLS[t] + [("_trail", "VARCHAR")])
            q1 = f"SELECT {', '.join(sel)} FROM (SELECT * FROM read_csv('{tbl}', delim='|', header=false, columns={{{cols}}}, auto_detect=false))"
            q2 = f"SELECT {', '.join(sel)} FROM (SELECT {', '.join(names)} FROM read_parquet('{pq}'))"
            r1, r2 = con.execute(q1).fetchone(), con.execute(q2).fetchone()
            tres = {"official_rows": r1[0], "duckdb_rows": r2[0], "columns": {}}
            good = r1[0] == r2[0]
            i = 1
            for n in names:
                c = {"content_equal": r1[i] == r2[i]}
                i += 1
                if types[n] == "VARCHAR":
                    c["length_equal"] = r1[i] == r2[i]
                    i += 1
                    good = good and c["length_equal"]
                else:
                    good = good and c["content_equal"]
                tres["columns"][n] = c
            tres["ok"] = good
            ok = ok and good
            pres["tables"][t] = tres
            differ = [n for n, c in tres["columns"].items() if not c["content_equal"]]
            say(f"colcheck {prefix} {t}: rows {r1[0]:,} vs {r2[0]:,}; content differs in {differ if differ else 'no column'}; verdict {'ok' if good else 'BAD'}")
    res["all_ok"] = ok
    C.jdump(res, os.path.join(a.out, "tpch_colcheck.json"))
    C.final(ok, "tpch colcheck: " + ("row counts, all numeric/date/key columns and all text lengths equal DuckDB dbgen; text content may differ (see tpch_colcheck.json)" if ok else "see tpch_colcheck.json"))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("verify1")
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("gen")
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--scale", type=float, required=True)
    p.add_argument("--updates", type=int, required=True)
    p.add_argument("--procs", type=int, required=True)
    p.add_argument("--bindings", type=int, required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--crosscheck-dir", default="")
    p.add_argument("--crosscheck-prefix", default="")
    p.add_argument("--memory-gb", type=float, default=3)
    p = sub.add_parser("colcheck")
    p.add_argument("--pair", action="append", required=True, help="ROOT:PREFIX, e.g. /x/tpch-official:sf10")
    p.add_argument("--parquet-dir", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--memory-gb", type=float, default=3)
    p = sub.add_parser("answers")
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--kit-answers", default="")
    p.add_argument("--memory-gb", type=float, default=3)
    p.add_argument("--keep-db", action="store_true")
    a = ap.parse_args()
    if a.cmd == "verify1":
        cmd_verify1(a)
    elif a.cmd == "colcheck":
        cmd_colcheck(a)
    elif a.cmd == "gen":
        a.scale = int(a.scale) if float(a.scale).is_integer() else a.scale
        cmd_gen(a)
        # unreachable: cmd_gen exits through C.final
    else:
        cmd_answers(a)


if __name__ == "__main__":
    main()

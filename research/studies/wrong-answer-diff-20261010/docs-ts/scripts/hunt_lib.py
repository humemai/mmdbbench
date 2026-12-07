# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed. (copied from validity-docs-ts-20261008)
"""Driver library for the validity hunt of the documents and time-series lanes (2026-10-06).

A scenario is a list of ops (dicts). Java (Hunt.java) executes them against ArcadeDB; the same ops are replayed on an in-memory DuckDB (the oracle)
through each op's "twin" text. Recorded queries are compared id by id.
"""
import json, math, os, re, subprocess, sys, time

H = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/wrong-answer-diff-20261010/docs-ts"
W = "$BUILD_SCRATCH/wad-20261010/w"
L = "$BUILD_SCRATCH/wad-20261010"
IMG = {"21": "eclipse-temurin:21-jdk", "25": "eclipse-temurin:25-jdk"}
LIB = {"main": L + "/lib-main-h", "off": L + "/lib-prev-h"}   # "off" here = the previous build ci-37842207157 (fd407f1bc0), not the official release
CLS = {"main": W + "/cls-main", "off": W + "/cls-off"}


def memavail_mb():
    for l in open("/proc/meminfo"):
        if l.startswith("MemAvailable"):
            return int(l.split()[1]) // 1024


def cm(p):
    return p.replace(W, "/w").replace(L, "/l")


def run_java(build, jdk, ops, tag, apc=None, timeout=1800, heap="2g", keep_db=False, reuse_root=False, root_tag=None):
    """Run the ops on one build and JDK; returns the list of output records. The root dir is W/run-<tag>-<build>-<jdk>."""
    while memavail_mb() < 12000:
        print("memory low, waiting", memavail_mb(), file=sys.stderr)
        time.sleep(30)
    root = f"{W}/run-{root_tag or tag}-{build}-{jdk}"
    if not reuse_root:
        os.system(f"rm -rf {root}; mkdir -p {root}/databases")
    script = root + "/script.jsonl"
    os.makedirs(f"{W}/out", exist_ok=True)
    outp = f"{W}/out/{tag}-{build}-{jdk}.jsonl"
    with open(script, "w") as f:
        for op in ops:
            f.write(json.dumps(op).replace(W, "/w") + "\n")
    jopts = [f"-Xms{heap}", f"-Xmx{heap}", "--add-modules=jdk.incubator.vector", "--enable-native-access=ALL-UNNAMED"]
    if jdk == "25":
        jopts.append("-XX:+UseCompactObjectHeaders")
    if apc:
        jopts.append(f"-XX:ActiveProcessorCount={apc}")
    uid = f"{os.getuid()}:{os.getgid()}"
    cmd = ["docker", "run", "--rm", "--cpuset-cpus", "6-7", "-m", "4g", "--memory-swap", "4g", "--user", uid, "-w", "/w", "--name", f"vh-{os.getpid()}-{tag}"[:60],
           "-v", f"{W}:/w", "-v", f"{L}:/l:ro", "-e", "HOME=/tmp", IMG[jdk],
           "nice", "-n", "19", "java", *jopts, "-cp", f"{cm(CLS[build])}:{cm(LIB[build])}/*", "Hunt", cm(root), cm(script), cm(outp)]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    el = time.time() - t0
    with open(f"{W}/out/{tag}-{build}-{jdk}.stderr", "w") as f:
        f.write(p.stdout[-20000:] + "\n--stderr--\n" + p.stderr[-20000:])
    recs = []
    if os.path.exists(outp):
        for l in open(outp):
            l = l.strip()
            if l:
                try:
                    recs.append(json.loads(l))
                except Exception:
                    recs.append({"id": "BADJSON", "raw": l[:200]})
    if p.returncode != 0:
        print(f"[{tag}-{build}-{jdk}] java exit {p.returncode}: {p.stderr[-500:]}", file=sys.stderr)
    if not keep_db:
        os.system(f"rm -rf {root}")
    return recs, el


def run_java_parts(build, jdk, parts, tag, apc=None, heap="2g"):
    """Runs the op lists one JVM after the other on the same database directory (the first ends in a halt = kill -9 style, no close); returns all records."""
    allrecs = []
    total = 0.0
    for i, ops in enumerate(parts):
        recs, el = run_java(build, jdk, ops, f"{tag}.p{i}", apc=apc, heap=heap, keep_db=(i < len(parts) - 1), reuse_root=(i > 0), root_tag=tag)
        allrecs += recs
        total += el
        if i > 0:
            pass
    return allrecs, total


def dec(s):
    k, v = s[0], s[1:]
    if k == "N":
        return None
    if k == "L":
        return int(v)
    if k == "D":
        return {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": float("-inf")}.get(v) if v in ("NaN", "Infinity", "-Infinity") else float(v)
    if k == "M":
        import decimal
        return decimal.Decimal(v)
    if k == "S" and len(v) >= 19 and v[4] == "-" and v[10] == " " and v[13] == ":":   # the HTTP form of a TS timestamp: 'YYYY-MM-DD HH:MM:SS[.fff]' (UTC)
        import datetime
        try:
            d = datetime.datetime.fromisoformat(v.replace(" ", "T"))
            delta = d - datetime.datetime(1970, 1, 1)
            return (delta.days * 86400 + delta.seconds) * 1000 + delta.microseconds // 1000
        except ValueError:
            pass
    if k == "S":
        return {"NaN": float("nan"), "PosInfinity": float("inf"), "NegInfinity": float("-inf")}.get(v, v) if v in ("NaN", "PosInfinity", "NegInfinity") else v
    if k == "B":
        return v == "true"
    if k == "O" and v.startswith("LocalDateTime:"):
        import datetime
        iso = v.split(":", 1)[1]
        m = re.match(r"^\+(\d{5,})-(\d\d)-(\d\d)T(\d\d):(\d\d)(?::(\d\d))?(?:\.(\d+))?$", iso)
        if m:   # a year beyond 9999: days from civil, proleptic Gregorian
            y, mo, d_, hh, mi, ss, fr = int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]), int(m[6] or 0), (m[7] or "0")
            yy = y - (1 if mo <= 2 else 0)
            era = yy // 400
            yoe = yy - era * 400
            doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d_ - 1
            doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
            days = era * 146097 + doe - 719468
            return ((days * 86400 + hh * 3600 + mi * 60 + ss) * 1000) + int((fr + "000")[:3])
        try:
            d = datetime.datetime.fromisoformat(iso)
        except ValueError:
            return ("O", v)
        delta = d - datetime.datetime(1970, 1, 1)
        return (delta.days * 86400 + delta.seconds) * 1000 + delta.microseconds // 1000   # ms since epoch, UTC
    return ("O", v)


CATS = {}


def cat(name):
    CATS[name] = CATS.get(name, 0) + 1
    return True


def veq(a, b, rel=1e-9, ab=1e-9):
    if a is None or b is None:
        if (isinstance(a, float) and a != a and b is None) or (isinstance(b, float) and b != b and a is None):
            return cat("NaN read where the oracle has NULL (the TS NaN-is-absent policy)")
        if a == 0 and b is None and not isinstance(a, bool):
            return cat("sum/avg-of-no-rows: arcadedb 0, standard NULL")   # category difference (known: the lane's digest notes it)
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    import decimal
    if isinstance(a, decimal.Decimal) or isinstance(b, decimal.Decimal):
        if isinstance(a, decimal.Decimal) and isinstance(b, decimal.Decimal):
            return a == b                       # exact: ArcadeDB's BigDecimal against DuckDB's DECIMAL
        x, y = float(a), float(b)               # a DECIMAL against a DOUBLE (an average): numeric closeness
        return math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            return a == b
        a, b = float(a), float(b)
        if math.isnan(a) or math.isnan(b):
            return math.isnan(a) and math.isnan(b)
        if math.isinf(a) or math.isinf(b):
            return a == b
        return math.isclose(a, b, rel_tol=rel, abs_tol=ab)
    return a == b


def skey(row):
    out = []
    for v in row:
        if v is None:
            out.append((0, 0, ""))
        elif isinstance(v, int) and not isinstance(v, bool):
            out.append((1, v, ""))
        elif type(v).__name__ == "Decimal":
            out.append((1, float(f"{float(v):.9g}"), ""))
        elif isinstance(v, float):
            out.append((1, 0.0 if math.isnan(v) else float(f"{v:.9g}"), ""))
        else:
            out.append((2, 0, str(v)))
    return out


def norm_rows(cols, rows, order_cols=None):
    """rows: list of lists decoded; returns dict col->values when order given by cols"""
    return rows


def compare(exp_cols, exp_rows, got_cols, got_rows, ordered):
    """exp_* from DuckDB, got_* from ArcadeDB (decoded). Columns matched by name (case-insensitive) when the names agree as sets, else by position."""
    if len(got_rows) == 0 and len(exp_rows) == 0:
        return []
    if len(got_rows) != len(exp_rows):
        return [f"row count: arcadedb {len(got_rows)} vs oracle {len(exp_rows)}"]
    gl = [c.lower() for c in got_cols]
    el = [c.lower() for c in exp_cols]
    if sorted(gl) == sorted(el) and len(set(gl)) == len(gl):
        idx = [gl.index(c) for c in el]
        got_rows = [[r[i] for i in idx] for r in got_rows]
    elif len(gl) != len(el):
        return [f"column count: arcadedb {got_cols} vs oracle {exp_cols}"]
    if not ordered:
        got_rows = sorted(got_rows, key=skey)
        exp_rows = sorted(exp_rows, key=skey)
    diffs = []
    for i, (g, e) in enumerate(zip(got_rows, exp_rows)):
        for j, (gv, ev) in enumerate(zip(g, e)):
            if not veq(gv, ev):
                diffs.append(f"row {i} col {el[j]}: arcadedb {gv!r} vs oracle {ev!r}")
                break
        if len(diffs) >= 5:
            break
    return diffs


def duck_replay(ops, duck):
    """Replays the ops on DuckDB; returns {id: (cols, rows, err)} for the recorded queries and {id: err} for commands."""
    res = {}
    for op in ops:
        t = op["op"]
        if t == "fresh":
            continue
        if t == "load" and "twin_table" in op:
            cols = ", ".join(f"'{n}': '{ty}'" for n, ty in zip(op["names"], op["twin_types"]))
            if os.path.getsize(op["file"]) == 0:
                duck.execute(f"CREATE TABLE {op['twin_table']} (" + ", ".join(f"{n} {ty}" for n, ty in zip(op["names"], op["twin_types"])) + ")")
                continue
            duck.execute(f"CREATE TABLE {op['twin_table']} AS SELECT * FROM read_csv('{op['file']}', header=false, delim='\t', quote='', escape='', nullstr='\\N', columns={{{cols}}})")
            continue
        if t == "twin":
            try:
                duck.execute(op["text"])
            except Exception as e:  # noqa: BLE001
                print("TWIN ERROR", op["text"][:200], e)
            continue
        if t == "load_twin" and os.path.getsize(op["file"]) == 0:
            continue
        if t == "load_twin":  # extra rows into an existing twin table
            cols = ", ".join(f"'{n}': '{ty}'" for n, ty in zip(op["names"], op["twin_types"]))
            duck.execute(f"INSERT INTO {op['twin_table']} SELECT * FROM read_csv('{op['file']}', header=false, delim='\t', quote='', escape='', nullstr='\\N', columns={{{cols}}})")
            continue
        if t in ("sql", "begin", "commit", "rollback") and "twin" in op:
            tw = op["twin"]
            if tw is None:
                continue
            try:
                cur = duck.execute(tw)
                if op.get("rec"):
                    rows = cur.fetchall()
                    res[op.get("id", t)] = ([d[0] for d in cur.description], [list(r) for r in rows], None)
                else:
                    res[op.get("id", t)] = (None, None, None)
            except Exception as e:  # noqa: BLE001
                res[op.get("id", t)] = (None, None, f"{type(e).__name__}: {str(e)[:200]}")
    return res


def check_stress(ops, recs, duck, label):
    """Every stress record: each query's distinct answers (more than one is an unstable answer) and each answer against the oracle (first rows)."""
    exp_all = duck_replay(ops, duck)   # loads the twin tables; stress ops carry no twin of their own
    findings = []
    nq = 0
    for r in recs:
        if r.get("op") != "stress":
            continue
        op = next(o for o in ops if o.get("op") == "stress" and o.get("id") == r["id"])
        for qi, qr in enumerate(r["queries"]):
            nq += 1
            tag = f"{r['id']}.q{qi}"
            if qr.get("err") and qr["err"] not in ("None", "null"):
                findings.append((tag, "error", f"{qr['err']} :: {qr['text'][:200]}"))
            ans = qr["answers"]
            if len(ans) > 1:
                findings.append((tag, "unstable-answer", f"{len(ans)} distinct answers over {qr['iters']} runs ({[a['count'] for a in ans]}) :: {qr['text'][:200]}"))
            cur = duck.execute(op["twins"][qi])
            ecols = [d[0] for d in cur.description]
            erows = [list(x) for x in cur.fetchall()]
            for a in ans:
                smp = a["sample"]
                grows = [[dec(x) for x in row] for row in smp["rows"]]
                keep = len(grows)
                ordered = op["ordered"][qi]
                if smp["n"] > keep and not ordered:
                    continue
                e = erows[:keep] if ordered else erows
                if smp["n"] != len(erows):
                    findings.append((tag, "wrong-answer", f"row count: arcadedb {smp['n']} vs oracle {len(erows)} :: {qr['text'][:200]}"))
                    continue
                d = compare(ecols, e, smp["cols"], grows, ordered)
                if d:
                    findings.append((tag, "wrong-answer", "; ".join(d[:3]) + f" :: {qr['text'][:200]}"))
    iters = sum(q["iters"] for r in recs if r.get("op") == "stress" for q in r["queries"])
    print(f"[{label}] stress queries {nq}, total runs {iters}, findings {len(findings)}")
    for f in findings[:12]:
        print("   ", f[0], f[1], f[2][:500])
    with open(f"{H}/out/{label}.findings.txt", "w") as fh:
        for f in findings:
            fh.write(f"{f[0]}\t{f[1]}\t{f[2]}\n")
    return findings


def check(ops, recs, duck, label, show=8, ordered_default=False):
    """Compare Java output records with the DuckDB replay. Returns list of (id, kind, detail)."""
    exp = duck_replay(ops, duck)
    got = {r["id"]: r for r in recs if "id" in r and r.get("op") not in ("load", "loadts", "settle", "engine", "note")}
    findings = []
    nq = nok = 0
    nonempty = 0
    for op in ops:
        if op["op"] == "expect":
            nq += 1
            errs = [got.get(i, {}).get("err") for i in op["any_err"]]
            if any(errs):
                nok += 1
            else:
                findings.append((op["id"], "expected-failure-missing", f"none of {op['any_err']} failed: {op.get('what', '')}"))
            continue
        if op["op"] != "sql" or "twin" not in op or op["twin"] is None:
            continue
        i = op["id"]
        g = got.get(i)
        e = exp.get(i)
        if g is None:
            findings.append((i, "missing", "no output record (a crash earlier?)"))
            continue
        nq += 1
        gerr, eerr = g.get("err"), e[2]
        if gerr or eerr:
            if op.get("rec") is False and op.get("allow_err"):
                # a command that may fail on both sides (duplicate key): both must fail or both succeed
                if bool(gerr) != bool(eerr):
                    findings.append((i, "error-mismatch", f"arcadedb err={gerr!r} oracle err={eerr!r}"))
                else:
                    nok += 1
                continue
            if bool(gerr) != bool(eerr):
                findings.append((i, "error-mismatch", f"arcadedb err={gerr!r} oracle err={eerr!r}\n  sql: {op['text'][:300]}"))
            else:
                nok += 1
            continue
        if not op.get("rec"):
            nok += 1
            continue
        gcols = g.get("cols") or []
        grows = [[dec(x) for x in r] for r in g.get("rows", [])]
        nonempty += 1 if grows else 0
        diffs = compare(e[0], e[1], gcols, grows, op.get("ordered", ordered_default))
        if diffs:
            findings.append((i, "wrong-answer", "; ".join(diffs[:3]) + f"\n  sql: {op['text'][:300]}"))
        else:
            nok += 1
    with open(f"{H}/out/{label}.findings.txt", "w") as fh:
        for f in findings:
            fh.write(f"{f[0]}\t{f[1]}\t{f[2]}\n")
    fam = {}
    for f in findings:
        k = f[0].split(".", 1)[1] if "." in f[0] else f[0]
        k = re.sub(r"\[.*", "", k)
        fam[k] = fam.get(k, 0) + 1
    if fam:
        print(f"[{label}] difference families: {fam}")
    print(f"[{label}] queries compared {nq}, agree {nok}, differences {len(findings)}, non-empty answers {nonempty}, categories {dict(CATS)}")
    for f in findings[:show]:
        print("   ", f[0], f[1], f[2])
    return findings

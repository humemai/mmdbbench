#!/usr/bin/env python3
"""REMOVE WHEN: the native-save-token-ab-laptop study (README, section "Second run, OUT=ab2") is finished. read_cost2.py ARM: ONE fresh process, the figures of the second run on a native tree (PYTHONPATH = arm A's tree = the CI wheel of main (87ecaf0 for OUT=ab2, 317ae30 for OUT=ab3; env2.sh), or
arm B's tree = A's tree with only _native/records.py and _native/database.py replaced by the files of PR 194 head (3492acb for OUT=ab2, 200309d for OUT=ab3; lazy fingerprint); ARM Z is A again). libarcadedb.so is the same file in A and B. Databases from build_dbs.py in $BENCH_DB.
The 14 figures of read_cost.py unchanged (see there: lookup_rid, lookup_key, first, select10k, expand2, cypher2 at two record sizes + the proj10k controls), plus two record figures, microseconds per save:
  save_SZ_us   per iteration: rec = db.lookup_by_rid(rid).modify(); rec.set("name", "sv<k>"); rec.save() inside an explicit `with db.transaction():` on every arm, NV distinct random records (small; medium: NV/2), a fifth of them as warm-up first.
               The figure is the WHOLE iteration (lookup + modify + set + save), because the PR moves the fingerprint into modify(); a timer on save() alone would hide it. INFO save <sz> phases prints the split (lookup / modify+set / save, not scored).
On arm A (main) save() has no conflict check; on B it fingerprints the values read (at modify()), then does one SELECT of the stored record, fingerprints and compares it, then the UPDATE.
Prints `RESULT <figure> <value> us`, `CHECK ok savecost` and `CHECK ok readcost` (the latter only when every check of reads AND saves held): every lookup hit, every select returned 10,000 rows, the arm's code is the arm's (tree x/armB/ or x/armA/,
records.py and database.py sha256 = the pinned ones of that arm, B has records._fingerprint and A has not, record rows carry the 3-member meta in BOTH arms (PR 194 reads take no fingerprint) and B's read record has no token yet), the projection control has no meta and the
expand figure has, every save raised nothing and every saved value reads back (name = the new value, id unchanged), and the conflict probe (a stale object saved after another object changed the record) raises on B and does not on A.
Env: BENCH_DB, EXPECT_RECORDS_SHA, EXPECT_DATABASE_SHA (the arm's pinned records.py and database.py sha256), NP, NT, NS, NJ as in read_cost.py, NV (saves, small, default 20000)."""
import hashlib, importlib, os, random, sys, time
import arcadedb as a
import arcadedb._native.records as records

ARM = sys.argv[1]
pc = time.perf_counter
root = os.environ["BENCH_DB"]
NP = int(os.environ.get("NP", 30_000)); NT = int(os.environ.get("NT", 3_000)); NS = int(os.environ.get("NS", 60)); NJ = int(os.environ.get("NJ", 100)); NV = int(os.environ.get("NV", 20_000))
N = 100_000
NVERT = {"small": 50_000, "medium": 20_000}   # graph vertex counts (VS, VM); NV above is the save op count
LIM = 10_000
ok = True


def res(name, total, count):
    print(f"\nRESULT {name} {total / count * 1e6:.9g} us", flush=True)


def info(msg):
    print(f"INFO {msg}", flush=True)


def fail(why):
    global ok
    ok = False
    info(f"FAILED {ARM}: {why}")


want_dir = "x/armB/" if ARM == "B" else "x/armA/"
if a.__backend__ != "native" or os.path.realpath(a.__file__).count(want_dir) != 1:
    fail(f"tree {os.path.realpath(a.__file__)} is not {want_dir}")
rec_sha = hashlib.sha256(open(records.__file__, "rb").read()).hexdigest()
# arm B's marker: _fingerprint up to PR 194 4023a03 (OUT=ab2, ab3), _snap from ea2b429 (OUT=ab4: values as read compared by value; 2026-11-04)
B_MARK = hasattr(records, "_fingerprint") or hasattr(records, "_snap")
SNAP_ATTR = "_token" if hasattr(records, "_fingerprint") else "_base"
info(f"records {records.__file__} sha256 {rec_sha} fingerprint={hasattr(records, '_fingerprint')} snap={hasattr(records, '_snap')}")
if os.path.realpath(records.__file__).count(want_dir) != 1 or rec_sha != os.environ.get("EXPECT_RECORDS_SHA"):
    fail(f"records.py {rec_sha} is not the pinned one of arm {ARM}")
if B_MARK != (ARM == "B"):
    fail(f"records B marker (_fingerprint or _snap) present={B_MARK} on arm {ARM}")
db_file = importlib.import_module("arcadedb._native.database").__file__
db_sha = hashlib.sha256(open(db_file, "rb").read()).hexdigest()
info(f"database {db_file} sha256 {db_sha}")
if os.path.realpath(db_file).count(want_dir) != 1 or db_sha != os.environ.get("EXPECT_DATABASE_SHA"):
    fail(f"database.py {db_sha} is not the pinned one of arm {ARM}")


def meta_shape(row):
    m = row._meta
    return "none" if not m else ("len%d" % len(m) + ("+token" if len(m) > 3 and m[3] else ""))


def arm_meta_ok(row, what):
    shape = meta_shape(row)
    info(f"meta {what} {shape}")
    if shape != "len3":
        fail(f"{what}: record meta is {shape} (PR 194 reads take no fingerprint: 3 members in every arm)")


def docs(sz):
    db = a.open_database(os.path.join(root, "docs_" + sz))
    rng = random.Random(11)
    ids = [rng.randrange(N) for _ in range(NP)]
    rid_of = {}
    for r in db.query("sql", "SELECT id, @rid AS rid FROM T"):
        rid_of[r.get("id")] = str(r.get("rid"))
    if len(rid_of) != N:
        fail(f"{sz}: {len(rid_of)} ids in T")
    rids = [rid_of[i] for i in ids]
    w = max(1, NP // 5)
    arm_meta_ok(db.query("sql", "SELECT FROM T WHERE id = ?", ids[0]).first(), f"{sz}.first")
    if db.query("sql", "SELECT id, name FROM T WHERE id = ?", ids[0]).first()._meta:
        fail(f"{sz}: a projection row has meta")
    for k in range(w):
        db.lookup_by_rid(rids[k]); db.lookup_by_key("T", ["id"], [ids[k]]); db.query("sql", "SELECT FROM T WHERE id = ?", ids[k]).first()
    t = pc()
    for rid in rids:
        d = db.lookup_by_rid(rid)
        if d.get("name") is None:
            fail("lookup_by_rid miss")
    res(f"lookup_rid_{sz}_us", pc() - t, NP)
    t = pc()
    for i in ids:
        d = db.lookup_by_key("T", ["id"], [i])
        if d is None or d.get("name") is None:
            fail("lookup_by_key miss"); continue
    res(f"lookup_key_{sz}_us", pc() - t, NP)
    t = pc()
    for i in ids:
        r = db.query("sql", "SELECT FROM T WHERE id = ?", i).first()
        if r is None or r.get("name") is None:
            fail("first miss"); continue
    res(f"first_{sz}_us", pc() - t, NP)
    nsel = NS if sz == "small" else max(2, NS // 6)
    nprj = NJ if sz == "small" else max(2, NJ * 2 // 5)
    q_sel, q_prj = f"SELECT FROM T LIMIT {LIM}", f"SELECT id, name FROM T LIMIT {LIM}"
    for _ in range(2):
        db.query("sql", q_sel).to_list(); db.query("sql", q_prj).to_list()
    arm_meta_ok(db.query("sql", q_sel).first(), f"{sz}.select10k")
    if db.query("sql", q_prj).first()._meta:
        fail(f"{sz}: proj10k rows have meta")
    t = pc()
    for _ in range(nsel):
        if len(db.query("sql", q_sel).to_list()) != LIM:
            fail("select10k row count")
    res(f"select10k_{sz}_us", pc() - t, nsel)
    t = pc()
    for _ in range(nprj):
        if len(db.query("sql", q_prj).to_list()) != LIM:
            fail("proj10k row count")
    res(f"proj10k_{sz}_us", pc() - t, nprj)
    db.close()


def graph(db, sz):
    vt, et = ("VS", "ES") if sz == "small" else ("VM", "EM")
    nt = NT if sz == "small" else max(10, NT // 2)
    rng = random.Random(21)
    ids = [rng.randrange(NVERT[sz]) for _ in range(nt)]
    q_exp = f"SELECT expand(out('{et}').out('{et}')) FROM {vt} WHERE id = ?"
    q_cy = f"MATCH (a:{vt} {{id: $id}})-[:{et}]->(b)-[:{et}]->(c) RETURN DISTINCT c"
    probe = next((i for i in ids if db.query("sql", q_exp, i).first() is not None), None)
    if probe is None:
        fail(f"{sz}: no 2-hop result in the sample")
    else:
        arm_meta_ok(db.query("sql", q_exp, probe).first(), f"{sz}.expand2")
        c = db.query("opencypher", q_cy, {"id": probe}).first()
        info(f"meta {sz}.cypher2 {meta_shape(c) if c is not None else 'no row'}")
    bad = 0
    for i in ids[:100]:
        e = {r.get_rid() for r in db.query("sql", q_exp, i)}
        c = len(db.query("opencypher", q_cy, {"id": i}).to_list())
        bad += len(e) != c
    info(f"xcheck {sz} expand-vs-cypher distinct counts differ for {bad} of 100 ids")
    for i in ids[: max(1, nt // 10)]:
        db.query("sql", q_exp, i).to_list(); db.query("opencypher", q_cy, {"id": i}).to_list()
    tot = 0
    t = pc()
    for i in ids:
        tot += len(db.query("sql", q_exp, i).to_list())
    res(f"expand2_{sz}_us", pc() - t, nt)
    tot_cy = 0
    t = pc()
    for i in ids:
        tot_cy += len(db.query("opencypher", q_cy, {"id": i}).to_list())
    res(f"cypher2_{sz}_us", pc() - t, nt)
    info(f"totals {sz} expand_rows={tot} cypher_rows={tot_cy} ops={nt}")
    if tot == 0 or tot_cy == 0:
        fail(f"{sz}: a traversal returned no rows")


def saves(sz):
    """save_SZ_us: lookup_by_rid(rid).modify(), set("name", ...), save() inside an explicit `with db.transaction():` on every arm (main's save() raises "Transaction not begun" outside one, and since PR 194 head 3492acb so does B's: no own-begin path exists); NV distinct random records (medium: NV/2), a fifth as warm-up first. Run last (it changes the working copy of the database)."""
    nv = NV if sz == "small" else max(10, NV // 2)
    w = max(1, nv // 5)
    db = a.open_database(os.path.join(root, "docs_" + sz))
    id_of = {}
    for r in db.query("sql", "SELECT id, @rid AS rid FROM T"):
        id_of[str(r.get("rid"))] = r.get("id")
    if len(id_of) != N:
        fail(f"{sz}: {len(id_of)} ids in T (saves)")
    rng = random.Random(41)
    pool = sorted(id_of)
    probe_rid = pool[0]
    picks = rng.sample(pool[1:], w + nv)   # distinct records, the probe record excluded
    # the arm's behaviour on a stale save (untimed, one record): B refuses (the fingerprint of what was read no longer matches), A overwrites silently
    stale, other = db.lookup_by_rid(probe_rid).modify(), db.lookup_by_rid(probe_rid).modify()
    other.set("name", "probe-other")
    with db.transaction():
        other.save()
    stale.set("name", "probe-stale")
    raised = None
    try:
        with db.transaction():
            stale.save()
    except Exception as e:
        raised = e
    info(f"txmode {sz} every save (warm-up, timed, probe) inside an explicit `with db.transaction():`, all arms")
    info(f"probe {sz} stale save raised={type(raised).__name__ if raised else None}: {str(raised)[:120] if raised else ''}")
    if (raised is not None) != (ARM == "B"):
        fail(f"{sz}: stale save raised={raised is not None} on arm {ARM} (B must refuse, A and Z overwrite)")
    stored = db.lookup_by_rid(probe_rid).get("name")
    if stored != ("probe-other" if ARM == "B" else "probe-stale"):
        fail(f"{sz}: after the stale-save probe the stored name is {stored!r}")
    d0 = db.lookup_by_rid(picks[0])
    tok = getattr(d0, SNAP_ATTR, "absent")
    info(f"savetoken {sz} read record {SNAP_ATTR}={'absent' if tok == 'absent' else ('set' if tok is not None else None)}")
    if (tok == "absent") == (ARM == "B"):
        fail(f"{sz}: {SNAP_ATTR} attribute presence {tok != 'absent'} on arm {ARM}")
    if ARM == "B" and tok is not None:
        fail(f"{sz}: B's read record holds a snapshot ({SNAP_ATTR}) before modify()")
    for k in range(w):
        r = db.lookup_by_rid(picks[k]).modify(); r.set("name", f"sv{k}")
        with db.transaction():
            r.save()
    t_lk = t_ms = t_sv = 0.0
    err = None
    t = pc()
    for k in range(w, w + nv):
        t1 = pc()
        r = db.lookup_by_rid(picks[k])
        t2 = pc()
        r = r.modify(); r.set("name", f"sv{k}")
        t3 = pc()
        try:
            with db.transaction():
                r.save()
        except Exception as e:
            err = e
            break
        t4 = pc()
        t_lk += t2 - t1; t_ms += t3 - t2; t_sv += t4 - t3
    total = pc() - t
    if err is not None:
        fail(f"{sz}: save raised {err!r}")
    else:
        res(f"save_{sz}_us", total, nv)
        info(f"save {sz} phases us/op: lookup {t_lk / nv * 1e6:.4g} modify+set {t_ms / nv * 1e6:.4g} save {t_sv / nv * 1e6:.4g} (sum {(t_lk + t_ms + t_sv) / nv * 1e6:.4g}) ops={nv}")
    bad = 0
    for k in range(w + nv):
        d = db.lookup_by_rid(picks[k])
        if d.get("name") != f"sv{k}" or d.get("id") != id_of[picks[k]]:
            bad += 1
    info(f"savecheck {sz} read back {w + nv} saved records, {bad} wrong")
    if bad:
        fail(f"{sz}: {bad} saved records do not read back as written")
    else:
        saved_ok.append(sz)
    db.close()


saved_ok = []
docs("small")
docs("medium")
gdb = a.open_database(os.path.join(root, "graph"))
graph(gdb, "small")
graph(gdb, "medium")
gdb.close()
saves("small")
saves("medium")
if sorted(saved_ok) == ["medium", "small"]:
    print("\nCHECK ok savecost", flush=True)
info(f"arm={ARM} tree={os.path.dirname(os.path.realpath(a.__file__))} NP={NP} NT={NT} NS={NS} NJ={NJ}")
print("\nCHECK ok readcost" if ok else f"\nCHECK FAILED readcost arm={ARM}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)

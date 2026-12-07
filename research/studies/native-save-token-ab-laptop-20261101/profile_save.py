#!/usr/bin/env python3
"""REMOVE WHEN: the native-save-token-ab-laptop study (README, section "Second run, OUT=ab2") is finished and its verdict is posted on ArcadeData/arcadedb-python PR 194.
profile_save.py ARM (A|B): UNTIMED (not scored) split of where one save() op spends its time on the medium documents (docs_medium: 100,000 records, 20 properties + a 768-float vector).
Same op as read_cost2.py saves(): rec = db.lookup_by_rid(rid).modify(); rec.set("name", ...); `with db.transaction(): rec.save()`, distinct random records, on a COPY of docs_medium ($BENCH_DB/docs_medium).
Env: BENCH_DB (directory holding docs_medium), EXPECT_RECORDS_SHA (the arm's pinned records.py sha256), NSAVES (default 2000), NPROF (cProfile saves, default 500), NWARM (default NSAVES//5), NMICRO (fingerprint micro split, default 300).
Four passes, each on its own distinct records:
  1. warm-up (NWARM saves), not reported.
  2. UNWRAPPED loop of NSAVES saves, per-iteration wall time: RESULT <arm> iter.unwrapped (the figure of read_cost2.py, here with no timer inside the library).
  3. WRAPPED loop of NSAVES saves: the library functions below are wrapped with perf_counter_ns timers (monkeypatching at class/module level, restored after). Wrapping adds roughly 0.1 us per timer, so the wrapped total is reported too (iter.wrapped);
     compare it with iter.unwrapped to see the timer cost.
  4. cProfile over NPROF saves with the wrappers REMOVED (so the profile sees the library as shipped), top 25 by cumulative time.
Plus a micro split of PR 194's _fingerprint (B only): _canon, repr, encode, blake2b timed apart on the props of one stored medium record.
Wrapped (all restored before pass 4):
  records._Mixin.modify, .set, .save           outer timers of the three record calls (phases `modify`, `set`, `save`)
  records._fingerprint (B only)                 attributed by call site: modify.fingerprint, set.fingerprint, save.fp_token (token missing at save), save.fp_stored (the stored row re-read for the compare), save.fp_after (RETURN AFTER row)
  NativeDatabase.lookup_by_rid                  outer timer (phase `lookup_by_rid`)
  NativeDatabase.query / .command               execution of the statement and decode of the first reply batch (the JSON/binary reply with the row incl. the 768 floats): lookup_by_rid.exec, save.select_exec (B: the re-read SELECT), save.update_exec (the UPDATE)
  NativeResultSet.first                         wrapping the row into NativeResult: lookup_by_rid.first, save.select_first (B), save.update_first (B: RETURN AFTER row; on A the UPDATE result is closed, not read)
  NativeDatabase.is_transaction_active          save.txn_check (B only calls it)
  TransactionContext.__enter__/__exit__         called by hand around save(): tx_enter (begin), tx_exit (commit)
Derived per iteration: <outer>.other = outer - sum of its timed children (for save: the compare `!=`, the f-strings, dict building, Python call overhead, and on A the result close()).
RESULT line: `RESULT <arm> <phase> median <us> us p90 <us> us n <count>` (n < NSAVES: the phase happened in only n iterations)."""
import cProfile, hashlib, io, os, pstats, random, sys, time

import arcadedb as a
import arcadedb._native.records as records
import arcadedb._native.database as dbmod

ARM = sys.argv[1]
if ARM not in ("A", "B"):
    sys.exit("ARM must be A or B")
pn = time.perf_counter_ns
root = os.environ["BENCH_DB"]
NS = int(os.environ.get("NSAVES", 2000))
NPROF = int(os.environ.get("NPROF", 500))
NW = int(os.environ.get("NWARM", max(1, NS // 5)))
NMICRO = int(os.environ.get("NMICRO", 300))
N = 100_000
ok = True


def info(msg):
    print(f"INFO {msg}", flush=True)


def fail(why):
    global ok
    ok = False
    info(f"FAILED {ARM}: {why}")


# ---- the arm is the arm's (as in read_cost2.py)
want_dir = "x/armB/" if ARM == "B" else "x/armA/"
if a.__backend__ != "native" or os.path.realpath(a.__file__).count(want_dir) != 1:
    fail(f"tree {os.path.realpath(a.__file__)} is not {want_dir}")
rec_sha = hashlib.sha256(open(records.__file__, "rb").read()).hexdigest()
info(f"records {records.__file__} sha256 {rec_sha} fingerprint={hasattr(records, '_fingerprint')}")
if rec_sha != os.environ.get("EXPECT_RECORDS_SHA"):
    fail(f"records.py {rec_sha} is not the pinned one of arm {ARM}")
if hasattr(records, "_fingerprint") != (ARM == "B"):
    fail(f"records._fingerprint present={hasattr(records, '_fingerprint')} on arm {ARM}")
if not ok:
    print("CHECK FAILED profile arm=" + ARM, flush=True)
    os._exit(1)

Mixin = records._Mixin
NDB = dbmod.NativeDatabase
NRS = dbmod.NativeResultSet
TXC = dbmod.TransactionContext

db = a.open_database(os.path.join(root, "docs_medium"))
rid_list = [str(r.get("rid")) for r in db.query("sql", "SELECT @rid AS rid FROM T")]
if len(rid_list) != N:
    fail(f"{len(rid_list)} records in T, expected {N}")
rng = random.Random(41)
need = NW + 2 * NS + NPROF + NMICRO + 2
picks = rng.sample(sorted(rid_list), need)
p_warm = picks[:NW]
p_unwr = picks[NW:NW + NS]
p_wrap = picks[NW + NS:NW + 2 * NS]
p_prof = picks[NW + 2 * NS:NW + 2 * NS + NPROF]
p_micro = picks[NW + 2 * NS + NPROF:]
probe = db.lookup_by_rid(p_micro[0])
info(f"record {p_micro[0]} properties {len(probe._props)} vector_len {len(probe._props.get('vector', probe._props.get('embedding', [])) or [])} types {sorted({type(v).__name__ for v in probe._props.values()})}")


def one_save(rid, tag):
    """The study's op; returns nothing. Not timed here."""
    r = db.lookup_by_rid(rid).modify()
    r.set("name", tag)
    with db.transaction():
        r.save()


# ---- pass 1: warm-up
for k, rid in enumerate(p_warm):
    one_save(rid, f"wu{k}")
info(f"warm-up {len(p_warm)} saves done")

# ---- pass 2: unwrapped loop
iter_unwr = []
for k, rid in enumerate(p_unwr):
    t = pn()
    one_save(rid, f"uw{k}")
    iter_unwr.append(pn() - t)

# ---- pass 3: wrapped loop
S = {"ctx": None, "last": None}
cur = {}


def add(phase, ns):
    cur[phase] = cur.get(phase, 0) + ns


orig = {}


def install():
    orig["modify"], orig["set"], orig["save"] = Mixin.modify, Mixin.set, Mixin.save
    orig["lookup"], orig["query"], orig["command"] = NDB.lookup_by_rid, NDB.query, NDB.command
    orig["first"], orig["txn"] = NRS.first, NDB.is_transaction_active
    orig["fp"] = getattr(records, "_fingerprint", None)

    def outer(name, fn):
        def w(self, *args, **kw):
            prev, S["ctx"] = S["ctx"], name
            if name == "save":
                S["last"] = None
            t = pn()
            try:
                return fn(self, *args, **kw)
            finally:
                dt = pn() - t
                S["ctx"] = prev
                add(name, dt)
        return w

    Mixin.modify = outer("modify", orig["modify"])
    Mixin.set = outer("set", orig["set"])
    Mixin.save = outer("save", orig["save"])
    NDB.lookup_by_rid = outer("lookup_by_rid", orig["lookup"])

    def stmt(kind, fn):
        def w(self, *args, **kw):
            ctx = S["ctx"]
            t = pn()
            rs = fn(self, *args, **kw)
            dt = pn() - t
            if ctx == "lookup_by_rid" and kind == "query":
                add("lookup_by_rid.exec", dt); rs._pfirst = "lookup_by_rid.first"
            elif ctx == "save" and kind == "query":
                add("save.select_exec", dt); rs._pfirst = "save.select_first"; S["last"] = "select"
            elif ctx == "save" and kind == "command":
                add("save.update_exec", dt); rs._pfirst = "save.update_first"; S["last"] = "update"
            return rs
        return w

    NDB.query = stmt("query", orig["query"])
    NDB.command = stmt("command", orig["command"])

    def first(self):
        t = pn()
        row = orig["first"](self)
        ph = getattr(self, "_pfirst", None)
        if ph:
            add(ph, pn() - t)
        return row

    NRS.first = first

    def txn(self):
        t = pn()
        v = orig["txn"](self)
        if S["ctx"] == "save":
            add("save.txn_check", pn() - t)
        return v

    NDB.is_transaction_active = txn

    if orig["fp"] is not None:
        site = {"modify": "modify.fingerprint", "set": "set.fingerprint"}
        by_last = {None: "save.fp_token", "select": "save.fp_stored", "update": "save.fp_after"}

        def fp(props):
            t = pn()
            v = orig["fp"](props)
            dt = pn() - t
            ctx = S["ctx"]
            if ctx == "save":
                add(by_last[S["last"]], dt)
            elif ctx in site:
                add(site[ctx], dt)
            return v

        records._fingerprint = fp


def uninstall():
    Mixin.modify, Mixin.set, Mixin.save = orig["modify"], orig["set"], orig["save"]
    NDB.lookup_by_rid, NDB.query, NDB.command = orig["lookup"], orig["query"], orig["command"]
    NRS.first, NDB.is_transaction_active = orig["first"], orig["txn"]
    if orig["fp"] is not None:
        records._fingerprint = orig["fp"]


rows = []   # one dict of phase -> ns per iteration
iter_wrap = []
install()
try:
    for k, rid in enumerate(p_wrap):
        cur.clear()
        S["ctx"] = None
        t0 = pn()
        r = db.lookup_by_rid(rid)
        r = r.modify()
        r.set("name", f"wr{k}")
        tx = db.transaction()
        t = pn()
        tx.__enter__()
        add("tx_enter", pn() - t)
        try:
            r.save()
        except BaseException:
            tx.__exit__(*sys.exc_info())
            raise
        t = pn()
        tx.__exit__(None, None, None)
        add("tx_exit", pn() - t)
        iter_wrap.append(pn() - t0)
        rows.append(dict(cur))
finally:
    uninstall()

# derived: outer.other
for row in rows:
    for outer_name in ("lookup_by_rid", "modify", "set", "save"):
        if outer_name in row:
            kids = sum(v for k2, v in row.items() if k2.startswith(outer_name + ".") and k2 != outer_name + ".other")
            row[outer_name + ".other"] = row[outer_name] - kids


def stats(vals):
    s = sorted(vals)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2, s[int(0.9 * (n - 1))], n


def result(phase, vals_ns):
    med, p90, n = stats(vals_ns)
    print(f"RESULT {ARM} {phase} median {med / 1e3:.4g} us p90 {p90 / 1e3:.4g} us n {n}", flush=True)


result("iter.unwrapped", iter_unwr)
result("iter.wrapped", iter_wrap)
order = ["lookup_by_rid", "lookup_by_rid.exec", "lookup_by_rid.first", "lookup_by_rid.other",
         "modify", "modify.fingerprint", "modify.other",
         "set", "set.fingerprint", "set.other",
         "tx_enter",
         "save", "save.txn_check", "save.fp_token", "save.select_exec", "save.select_first", "save.fp_stored",
         "save.update_exec", "save.update_first", "save.fp_after", "save.other",
         "tx_exit"]
for ph in order:
    vals = [row[ph] for row in rows if ph in row]
    if vals:
        result(ph, vals)
sums = [sum(row.get(k2, 0) for k2 in ("lookup_by_rid", "modify", "set", "tx_enter", "save", "tx_exit")) for row in rows]
result("iter.sum_of_phases", sums)

# ---- micro split of PR 194's fingerprint (B only)
if ARM == "B":
    props = db.lookup_by_rid(p_micro[1])._props
    if hasattr(records, "_canon"):   # the head of the second run (canonical copy, repr, encode, hash)
        t_canon, t_repr, t_enc, t_hash = [], [], [], []
        for _ in range(NMICRO):
            t = pn(); c = records._canon(props); t1 = pn()
            s = repr(c); t2 = pn()
            e = s.encode(); t3 = pn()
            hashlib.blake2b(e, digest_size=16).digest(); t4 = pn()
            t_canon.append(t1 - t); t_repr.append(t2 - t1); t_enc.append(t3 - t2); t_hash.append(t4 - t3)
        info(f"fingerprint micro: repr length {len(s)} chars, {len(e)} bytes; props {len(props)}")
        for nm, v in (("fp.canon", t_canon), ("fp.repr", t_repr), ("fp.encode", t_enc), ("fp.blake2b", t_hash)):
            result(nm, v)
    else:   # 2026-11-04, the byte-encoded fingerprint (PR 194 5cd0a91 and later): the values are packed by _enc, then hashed once
        t_pack, t_hash = [], []
        for _ in range(NMICRO):
            out = bytearray()
            t = pn(); records._enc(props, out); t1 = pn()
            hashlib.blake2b(out, digest_size=16).digest(); t2 = pn()
            t_pack.append(t1 - t); t_hash.append(t2 - t1)
        info(f"fingerprint micro: packed length {len(out)} bytes; props {len(props)}")
        for nm, v in (("fp.pack", t_pack), ("fp.blake2b", t_hash)):
            result(nm, v)

# ---- pass 4: cProfile on the unwrapped library
prof = cProfile.Profile()
prof.enable()
for k, rid in enumerate(p_prof):
    one_save(rid, f"pf{k}")
prof.disable()
buf = io.StringIO()
pstats.Stats(prof, stream=buf).strip_dirs().sort_stats("cumulative").print_stats(25)
print(f"INFO cProfile arm {ARM} over {len(p_prof)} saves (lookup+modify+set+save, library unwrapped), top 25 by cumulative time:", flush=True)
print(buf.getvalue(), flush=True)

# ---- the saves wrote what they should (spot check: last 50 of the wrapped loop)
bad = sum(1 for k in range(len(p_wrap) - 50, len(p_wrap)) if db.lookup_by_rid(p_wrap[k]).get("name") != f"wr{k}")
info(f"readback of the last 50 wrapped saves, {bad} wrong")
if bad:
    fail(f"{bad} wrapped saves do not read back")
db.close()
print("\nCHECK ok profile" if ok else f"\nCHECK FAILED profile arm={ARM}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)

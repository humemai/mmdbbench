#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-optin-ab-laptop-20261104 study is finished. fnn.py DIM FORM ARM: ONE fresh process, native wheel, one find_nearest form
(ArcadeData/arcadedb-python#204, reworked as an explicit opt-in `include_vector=False`; arm A = PR #203's code, arm B = A plus #204's new head, arm Z = A).

Harness of ../find-nearest-native-ab-laptop-20261103/fnn.py. Opens the prebuilt database FNN_DB (document type Doc, 100,000 rows, LSM_VECTOR COSINE index Doc[embedding], built once by
vecparam-107's base wheel) READ-ONLY, gets the index with db.schema.get_vector_index("Doc", "embedding"), runs NW untimed warm-up calls and NQ timed calls (one at a time, rows 200..999 of
q.npy twice; inputs built BEFORE the timer). Env SCALE (dry runs) divides NQ. Figures: p50_ms, p95_ms, qps.
Forms (what ONE timed call does; k = 10):
  dft_none  idx.find_nearest(q, 10)                          no property of the hits is read      (default call, every arm)
  dft_id    the same, then rec.get("id") of every hit
  dft_vec   the same, then rec.get("id") and rec.get("embedding") of every hit
  opt_none / opt_id / opt_vec   the same three reads. Arm B calls idx.find_nearest(q, 10, include_vector=False); arms A and Z call idx.find_nearest(q, 10) (#203's code has no keyword: the default is what a
            caller who needs only ids gets today, so B/A is the opt-in against today's call)
  sql_id    the statement path SELECT id, distance FROM (SELECT expand(vectorNeighbors(...))) (control, untouched by the PR)
UNTIMED after the timed block: (1) answers: for the first 100 queries the (id, repr(distance)) of the form's call equal those of the statement on the same side; DIGEST = sha256 of them (must be equal between arms);
for every non-sql form also: the vector and to_dict() of 20 hits equal db.lookup_by_rid(rid) (HITS); (2) PATH proof on one real call, with a spy on the statement text sent by Database.query and a counter on lookup_by_rid:
the search statement drops the vector ("!" in it) only on arm B in the opt_* forms, never in a dft_* form or on A and Z; hits are lazy (`_lazy` set) only on arm B in opt_none and opt_id (opt_vec and every dft_* form read the vector or never drop it:
the proof call of opt_vec on B fills its hits), lookups in the call: 0 everywhere except opt_vec on B (exactly 10, one per hit); (3) the database files are unchanged by the read-only open (names, sizes; the native engine rewrites
last-tx-id.bin and statistics.json, same size, allowed and printed). `CHECK ok <UNIT>` only when none of these failed."""
import hashlib, os, sys, time
import numpy as np
T = time.perf_counter
DIM, FORM, ARM = int(sys.argv[1]), sys.argv[2], sys.argv[3]
UNIT = f"{DIM}-{FORM}"
SCALE = max(1, int(os.environ.get("SCALE", "1")))
NID, NW = 100, 100
FORMS = ("dft_none", "dft_id", "dft_vec", "opt_none", "opt_id", "opt_vec", "sql_id")
if FORM not in FORMS or ARM not in ("A", "B", "Z"):
    raise SystemExit(f"unknown form/arm {FORM} {ARM}")
OPT = FORM.startswith("opt_") and ARM == "B"     # the only call that passes the keyword
READS = FORM.split("_", 1)[1]                    # none | id | vec | (sql: id)
DB = os.environ["FNN_DB"]
Q = np.ascontiguousarray(np.load(os.path.join(os.environ["FNN_DATA"], f"dbpedia-openai3-{DIM}-100000", "q.npy"), mmap_mode="r"), dtype=np.float32)
QID, QW = Q[:NID], Q[NID:NID + NW]
QT = np.concatenate([Q[200:]] * 2)[:max(200, 1600 // SCALE)]
NQ = len(QT)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def info(s): print(f"\nINFO {s}", flush=True)
def sig(path):
    out = []
    for r, _, fs in os.walk(path):
        for f in sorted(fs):
            s = os.stat(os.path.join(r, f)); out.append((os.path.relpath(os.path.join(r, f), path), s.st_size, s.st_mtime_ns))
    return sorted(out)
sig0 = sig(DB)
import arcadedb as a
why = []
if a.__backend__ != "native": why.append(f"backend {a.__backend__} != native")
SQL = "SELECT id, distance FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10)))"
db = a.open_database(DB, read_only=True)
if not db.is_read_only(): why.append("database is not read-only")
idx = db.schema.get_vector_index("Doc", "embedding")
info(f"backend {a.__backend__} version {a.__version__} arm {ARM} unit {UNIT} opt_in_call {OPT} nq {NQ} nw {NW} file {a.__file__}")
def search(qv):
    return idx.find_nearest(qv, 10, include_vector=False) if OPT else idx.find_nearest(qv, 10)
def one(qv):
    """the work of ONE timed call; returns what the call produced."""
    if FORM == "sql_id": return db.query("sql", SQL, qv).to_list()
    hits = search(qv)
    if READS in ("id", "vec"):
        for rec, _ in hits:
            rec.get("id")
            if READS == "vec": rec.get("embedding")
    return hits
inp = list(QT); winp = list(QW)
for qv in winp: one(qv)
lat = np.empty(NQ); short = 0
for i, qv in enumerate(inp):
    t = T(); out = one(qv); lat[i] = T() - t
    if len(out) != 10: short += 1
res("p50_ms", float(np.percentile(lat, 50)) * 1000, "ms"); res("p95_ms", float(np.percentile(lat, 95)) * 1000, "ms"); res("qps", NQ / float(lat.sum()), "1/s")
if short: why.append(f"{short} timed calls without 10 hits")
# ---- untimed: answers ----
def ref_answer(q):
    rows = db.query("sql", SQL, q).to_list()
    return [(int(r["id"]), repr(float(r["distance"]))) for r in rows]
def got_answer(qv):
    if FORM == "sql_id": return ref_answer(qv)
    return [(int(rec.get("id")), repr(float(d))) for rec, d in search(qv)]
h = hashlib.sha256(); bad = 0
for qi, q in enumerate(QID):
    got = got_answer(q); ref = ref_answer(q)
    if len(got) != 10: why.append(f"query {qi}: {len(got)} hits")
    if got != ref: bad += 1
    h.update((f"{qi}|" + ",".join(f"{i}:{d}" for i, d in got) + "\n").encode())
print(f"\nDIGEST {UNIT} {h.hexdigest()}", flush=True); info(f"answers: {bad} of {NID} queries differ from the statement path on this side")
if bad: why.append(f"ANSWERS {bad} of {NID} queries differ from the statement path")
if FORM != "sql_id":
    nbad = 0
    for q in QID[:20]:
        for rec, _ in search(q):
            full = db.lookup_by_rid(rec.get_rid())
            if list(rec.get("embedding")) != list(full.get("embedding")) or rec.to_dict() != full.to_dict(): nbad += 1
    if nbad: why.append(f"HITS {nbad} hits differ from lookup_by_rid")
# ---- untimed: the path ----
texts = []; nl = []
orig_q = type(db).query; orig_l = type(db).lookup_by_rid
def spy_q(self, language, command, *args):
    texts.append(command); return orig_q(self, language, command, *args)
def counting(self, rid, *x, **k): nl.append(str(rid)); return orig_l(self, rid, *x, **k)
type(db).query = spy_q; type(db).lookup_by_rid = counting
try: out = one(QID[0])
finally: type(db).query = orig_q; type(db).lookup_by_rid = orig_l
if FORM != "sql_id":
    st = [t for t in texts if "vectorNeighbors" in t]
    drops = bool(st) and "!" in st[0]
    lazy = getattr(out[0][0], "_lazy", None)
    print(f"\nPROOF {UNIT} {ARM} statements {len(st)} drops_vector {drops} lazy {sorted(lazy) if lazy else None} lookups_in_call {len(nl)}", flush=True)
    if len(st) != 1: why.append(f"PATH {len(st)} search statements in one call")
    if drops != OPT: why.append(f"PATH arm {ARM} form {FORM}: the search statement {'drops' if drops else 'keeps'} the vector, expected {'drop' if OPT else 'keep'}")
    if FORM in ("opt_none", "opt_id") and bool(lazy) != OPT: why.append(f"PATH arm {ARM} form {FORM}: hit _lazy is {lazy!r}")
    if FORM.startswith("dft_") and lazy: why.append(f"PATH arm {ARM} form {FORM}: a default hit is lazy ({lazy!r})")
    want_l = 10 if (OPT and FORM == "opt_vec") else 0
    if len(nl) != want_l: why.append(f"PATH {len(nl)} lookups in one call of arm {ARM} form {FORM}, expected {want_l}")
try: db.close()
except Exception: pass
sig1 = sig(DB)
META = ("last-tx-id.bin", "statistics.json")
strip = lambda sg: [(n, s, 0 if os.path.basename(n) in META else m) for n, s, m in sg]
touched = sorted({n for n, _, _ in set(sig1) ^ set(sig0)})
if strip(sig0) != strip(sig1): why.append("DBFILES changed by the read-only open: " + str(touched[:5]))
info("dbfiles touched by the open (metadata only, same size): " + (",".join(touched) or "none"))
print(f"\nCHECK {'FAIL' if why else 'ok'} {UNIT}" + (": " + "; ".join(why)[:900] if why else ""), flush=True)

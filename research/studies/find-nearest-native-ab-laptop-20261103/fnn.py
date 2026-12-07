#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. fnn.py STUDY DIM FORM ARM: ONE fresh process, native wheel, one find_nearest form
(ArcadeData/arcadedb-python#203 STUDY=nd: query encoding; #204 STUDY=lz: hits without the indexed vector).

Opens the prebuilt database FNN_DB (document type Doc, 100,000 rows, LSM_VECTOR COSINE index Doc[embedding], built once by the BASE wheel, shared with
../vecparam-107-ab-laptop-20261028) READ-ONLY, gets the index with db.schema.get_vector_index("Doc", "embedding"), runs NW untimed warm-up calls and NQ timed calls
(one at a time, rows 200..999 of q.npy twice; inputs built BEFORE the timer). Env SCALE (dry runs) divides NQ. Figures: p50_ms (gating), p95_ms, qps.
Forms nd: fn_f32 (float32 array), fn_f64 (float64 array float32 would round), fn_list32 (np.float32(v).tolist()), fn_list64 (list of doubles float32 cannot hold);
control sql_f32 = the statement path, untouched by the PR (B/A must be 1.00). Forms lz: hit_none (find_nearest, no property read), hit_id (reads id of every
hit), hit_vec (reads id and the vector of every hit: the PR's extra-lookup case), control sql_id.
UNTIMED after the timed block: (1) answers: for the first 100 queries the (id, repr(distance)) of find_nearest in FORM must equal those of the SQL statement
with a float32 array on the same side (fn_f64 and fn_list64 are compared to the statement with the same float32 rounding of the query); DIGEST = sha256 of them (must be
equal between arms); lz also: hit_vec's vector equals db.lookup_by_rid(rid).get("embedding") and hit.to_dict() equals the lookup's, for 20 hits; (2) PATH proof on one real
call: nd = a spy on arcadedb._native.database.encode_params (B: the text holds "B" and not "BL", floats == DIM; A: "BL" for the float32 forms, no side buffer for the
float64 forms); lz = the hit's _lazy attribute (B: the set of omitted columns, A: None) and a lookup_by_rid count of 0 for hit_id/hit_none on both arms;
(3) the database files are unchanged by the read-only open (names, sizes; the native engine rewrites last-tx-id.bin and statistics.json, same size, allowed and printed).
`CHECK ok <UNIT>` only when none of these failed."""
import hashlib, os, sys, time
import numpy as np
T = time.perf_counter
STUDY, DIM, FORM, ARM = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
UNIT = f"{DIM}-{FORM}"
SCALE = max(1, int(os.environ.get("SCALE", "1")))
NID, NW = 100, 100
FORMS = {"nd": ("fn_f32", "fn_f64", "fn_list32", "fn_list64", "sql_f32"), "lz": ("hit_none", "hit_id", "hit_vec", "sql_id")}
if STUDY not in FORMS or FORM not in FORMS[STUDY]:
    raise SystemExit(f"unknown study/form {STUDY} {FORM}")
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
idx = db.schema.get_vector_index("Doc", "embedding")   # on the schema object on main (both builds); the 2026-10 harness called db.get_vector_index
info(f"backend {a.__backend__} version {a.__version__} arm {ARM} study {STUDY} unit {UNIT} nq {NQ} nw {NW} file {a.__file__}")
def rounded(q): return q.astype(np.float64) + 2.0 ** -40
def query_of(form, q):
    if form in ("fn_f32", "sql_f32", "sql_id", "hit_none", "hit_id", "hit_vec"): return q
    if form == "fn_f64": return rounded(q)
    if form == "fn_list32": return np.float32(q).tolist()
    if form == "fn_list64": return rounded(q).tolist()
    raise SystemExit(form)
def one(form, qv):
    """the work of ONE timed call in FORM; returns what the call produced."""
    if form.startswith("sql_"): return db.query("sql", SQL, qv).to_list()
    hits = idx.find_nearest(qv, 10)
    if form == "hit_id" or form == "hit_vec":
        for rec, _ in hits:
            rec.get("id")
            if form == "hit_vec": rec.get("embedding")
    return hits
inp = [query_of(FORM, q) for q in QT]; winp = [query_of(FORM, q) for q in QW]
for qv in winp: one(FORM, qv)
lat = np.empty(NQ); short = 0
for i, qv in enumerate(inp):
    t = T(); out = one(FORM, qv); lat[i] = T() - t
    if len(out) != 10: short += 1
res("p50_ms", float(np.percentile(lat, 50)) * 1000, "ms"); res("p95_ms", float(np.percentile(lat, 95)) * 1000, "ms"); res("qps", NQ / float(lat.sum()), "1/s")
if short: why.append(f"{short} timed calls without 10 hits")
# ---- untimed: answers ----
def ref_answer(q):
    rows = db.query("sql", SQL, np.asarray(q, dtype=np.float32)).to_list()
    return [(int(r["id"]), repr(float(r["distance"]))) for r in rows]
def got_answer(form, qv):
    if form.startswith("sql_"): return [(int(r["id"]), repr(float(r["distance"]))) for r in db.query("sql", SQL, qv).to_list()]
    return [(int(rec.get("id")), repr(float(d))) for rec, d in idx.find_nearest(qv, 10)]
h = hashlib.sha256(); bad = 0
for qi, q in enumerate(QID):
    got = got_answer(FORM, query_of(FORM, q)); ref = ref_answer(query_of(FORM, q) if FORM in ("fn_f64", "fn_list64") else q)
    if len(got) != 10: why.append(f"query {qi}: {len(got)} hits")
    if got != ref: bad += 1
    h.update((f"{qi}|" + ",".join(f"{i}:{d}" for i, d in got) + "\n").encode())
print(f"\nDIGEST {UNIT} {h.hexdigest()}", flush=True); info(f"answers: {bad} of {NID} queries differ from the statement path on this side")
if bad: why.append(f"ANSWERS {bad} of {NID} queries differ from the statement path")
if STUDY == "lz" and not FORM.startswith("sql_"):
    nbad = 0
    for q in QID[:20]:
        for rec, _ in idx.find_nearest(q, 10):
            full = db.lookup_by_rid(rec.get_rid())
            if list(rec.get("embedding")) != list(full.get("embedding")) or rec.to_dict() != full.to_dict(): nbad += 1
    if nbad: why.append(f"HITS {nbad} hits differ from lookup_by_rid")
# ---- untimed: the path ----
import arcadedb._native.database as nd
qv0 = query_of(FORM, QID[0]); rec_ = []; orig = nd.encode_params; nl = []
def spy(args_, binary=False):
    r = orig(args_, binary); rec_.append(r); return r
nd.encode_params = spy
orig_lookup = type(db).lookup_by_rid
def counting(self, rid, *x, **k): nl.append(str(rid)); return orig_lookup(self, rid, *x, **k)
type(db).lookup_by_rid = counting
try: out = one(FORM, qv0)
finally: nd.encode_params = orig; type(db).lookup_by_rid = orig_lookup
enc = [r for r in rec_ if isinstance(r, tuple) and r[2] == DIM]
text = enc[0][0] if enc else ""; floats = enc[0][2] if enc else 0
if STUDY == "nd":
    side = '"B"' in text and '"BL"' not in text
    want = {"fn_f32": ARM == "B", "fn_f64": ARM == "B", "fn_list32": ARM == "B", "fn_list64": ARM == "B"}.get(FORM)
    print(f"\nPROOF {UNIT} {ARM} nd side_buffer_floats {floats} tag_B {'\"B\"' in text} tag_BL {'\"BL\"' in text} text_bytes {len(text)}", flush=True)
    if want is not None and side != want: why.append(f"PATH arm {ARM} form {FORM}: float32 array side buffer {'taken' if side else 'NOT taken'}, expected {'taken' if want else 'not taken'}")
elif not FORM.startswith("sql_"):
    lazy = getattr(out[0][0], "_lazy", None)
    print(f"\nPROOF {UNIT} {ARM} lz lazy {sorted(lazy) if lazy else None} lookups_in_call {len(nl)}", flush=True)
    # hit_vec reads the vector in the proof call, which loads a lazy hit (B: _lazy becomes None): the laziness proof applies to the forms that read no vector
    if FORM in ("hit_id", "hit_none") and bool(lazy) != (ARM == "B"): why.append(f"PATH arm {ARM}: hit _lazy is {lazy!r}")
    if FORM in ("hit_id", "hit_none") and nl: why.append(f"PATH {len(nl)} lookups in a call that reads no vector")
try: db.close()
except Exception: pass
sig1 = sig(DB)
META = ("last-tx-id.bin", "statistics.json")
strip = lambda sg: [(n, s, 0 if os.path.basename(n) in META else m) for n, s, m in sg]
touched = sorted({n for n, _, _ in set(sig1) ^ set(sig0)})
if strip(sig0) != strip(sig1): why.append("DBFILES changed by the read-only open: " + str(touched[:5]))
info("dbfiles touched by the open (metadata only, same size): " + (",".join(touched) or "none"))
print(f"\nCHECK {'FAIL' if why else 'ok'} {UNIT}" + (": " + "; ".join(why)[:900] if why else ""), flush=True)

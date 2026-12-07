#!/usr/bin/env python3
"""REMOVE WHEN: the vecparam-107-ab-laptop study is finished. vp.py KIND DIM FORM ARM: ONE fresh process, ONE input form for the query vector (ArcadeData/arcadedb-python#107). KIND jvm|native, DIM 1536|256, ARM A (base 40ce107) | B (PR #107 head).
Opens the prebuilt database VP_DB (document type Doc, 100,000 rows, LSM_VECTOR COSINE index Doc[embedding]) READ-ONLY, then runs the statement
  SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))      (positional forms; the named forms use :q)
with the query vector in FORM, NW warm-up calls and NQ timed calls (one at a time; rows 100..199 and 200..999 of q.npy, 2 passes over 200..999; the input objects are built BEFORE the timer, as a user holding a list or array has them);
the timer wraps db.query(...).to_list(), so it includes the parameter encoding and the 10 result rows. Figures: p50_ms, p95_ms, qps. Env SCALE (dry runs) divides NQ.
Forms JVM: pos_list ([q.tolist()]), named_list ({"q": list}), named_f64 ({"q": float64 array}) are TREATED; ctl_pos_f32 (float32 array), ctl_pos_f64 (positional float64 array, already one float[] before the PR) are controls.
Forms native: pos_list32, named_list32 (lists from a float32 model: np.float32(v).tolist(), exact in float32; tag BL after the PR) are TREATED; ctl_pos_list64 (a list of doubles float32 cannot hold: stays JSON text) and ctl_pos_f32 are controls.
UNTIMED after the timed block: (1) answers: the ids of the first 100 queries in FORM, DIGEST = sha256 of them; they must equal the ids of the float32-array form on the same side (ctl_pos_list64: reported, not enforced);
(2) PATH proof on one real db.query call: JVM = a spy on type_conversion._boxed_doubles (present only in the head) counts the double[] crossings, and Database._java_parameters shows the Java object the engine gets (class, size, sha256 of its values);
native = a spy on arcadedb._native.database.encode_params shows the JSON text size, the float32 side buffer bytes and whether the text holds the tag BL. The CHECK demands the head takes the fast path for the treated forms ONLY and the base never does;
(3) the database files are unchanged by the read-only open (names, sizes, mtimes; the native engine rewrites last-tx-id.bin and statistics.json, same size, which is allowed and printed). `CHECK ok <KIND><DIM>-<FORM>` only when everything holds."""
import hashlib, os, sys, time
import numpy as np
T = time.perf_counter
KIND, DIM, FORM, ARM = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
UNIT = f"{KIND}{DIM}-{FORM}"
SCALE = max(1, int(os.environ.get("SCALE", "1")))
NID, NW = 100, 100
JVM_TREATED = ("pos_list", "named_list", "named_f64"); NAT_TREATED = ("pos_list32", "named_list32")
TREATED = JVM_TREATED if KIND == "jvm" else NAT_TREATED
DB = os.environ["VP_DB"]
Q = np.ascontiguousarray(np.load(os.path.join(os.environ["VP_DATA"], f"dbpedia-openai3-{DIM}-100000", "q.npy"), mmap_mode="r"), dtype=np.float32)
QID, QW = Q[:NID], Q[NID:NID + NW]; QT = np.concatenate([Q[200:]] * 2)[:max(200, 1600 // SCALE)]   # 1600 timed calls (rows 200..999 twice); dry runs SCALE 8: 200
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
if a.__backend__ != KIND: why.append(f"backend {a.__backend__} != {KIND}")
SQLP = "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))"
SQLN = "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', :q, 10, { efSearch: 100 })))"
def make(form, q):
    """(statement, args tuple) for ONE query vector in FORM."""
    if form in ("pos_list", "pos_list32"): return SQLP, ([q.tolist()],)
    if form in ("named_list", "named_list32"): return SQLN, ({"q": q.tolist()},)
    if form == "named_f64": return SQLN, ({"q": q.astype(np.float64)},)
    if form == "ctl_pos_f32": return SQLP, (q,)
    if form == "ctl_pos_f64": return SQLP, (q.astype(np.float64),)
    if form == "ctl_pos_list64": return SQLP, ([(q.astype(np.float64) + 2.0 ** -40).tolist()],)
    raise SystemExit(f"unknown form {FORM}")
db = a.open_database(DB, read_only=True)
if not db.is_read_only(): why.append("database is not read-only")
try:
    import jpype
    heap = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
except Exception: heap = 0.0
info(f"backend {a.__backend__} version {a.__version__} arm {ARM} unit {UNIT} nq {NQ} nw {NW} heap_max_mib {heap:.0f} file {a.__file__}")
res("heap_max_mib", heap, "MiB")
def ids_of(form, q, check=True):
    sql, args = make(form, q); rows = db.query("sql", sql, *args).to_list()
    return [int(r["id"]) for r in rows]
inp = [make(FORM, q) for q in QT]; winp = [make(FORM, q) for q in QW]
for sql, args in winp: db.query("sql", sql, *args).to_list()
lat = np.empty(NQ); short = 0
for i, (sql, args) in enumerate(inp):
    t = T(); rows = db.query("sql", sql, *args).to_list(); lat[i] = T() - t
    if len(rows) != 10: short += 1
res("p50_ms", float(np.percentile(lat, 50)) * 1000, "ms"); res("p95_ms", float(np.percentile(lat, 95)) * 1000, "ms"); res("qps", NQ / float(lat.sum()), "1/s")
if short: why.append(f"{short} timed calls without 10 hits")
# ---- untimed: answers ----
h = hashlib.sha256(); bad = 0
for qi, q in enumerate(QID):
    got = ids_of(FORM, q); ref = ids_of("ctl_pos_f32", q)
    if len(got) != 10: why.append(f"query {qi}: {len(got)} hits")
    if got != ref: bad += 1
    h.update((f"{qi}|" + ",".join(map(str, got)) + "\n").encode())
print(f"\nDIGEST {UNIT} {h.hexdigest()}", flush=True); info(f"answers: {bad} of {NID} queries differ from the float32-array form on this side" + (" (not enforced: doubles float32 cannot hold)" if FORM == "ctl_pos_list64" else ""))
if bad and FORM != "ctl_pos_list64": why.append(f"ANSWERS {bad} of {NID} queries differ from the float32-array form")
# ---- untimed: the path ----
sql, args = make(FORM, QID[0]); fast = False
if KIND == "jvm":
    from arcadedb import type_conversion as tc
    from arcadedb.core import Database
    calls = []; orig = getattr(tc, "_boxed_doubles", None)
    if orig is not None:
        def spy(values, jpt): calls.append(len(values)); return orig(values, jpt)
        tc._boxed_doubles = spy
    try: db.query("sql", sql, *args).to_list()
    finally:
        if orig is not None: tc._boxed_doubles = orig
    conv = Database._java_parameters(args)
    el = conv.get("q") if hasattr(conv, "get") else conv[0]
    cls = str(el.getClass().getName()); n = int(el.size()) if hasattr(el, "size") else len(el)
    if cls == "java.util.ArrayList":
        vals = np.array([float(el.get(i)) for i in range(n)], dtype=np.float64); ecl = sorted({str(el.get(i).getClass().getName()) for i in range(n)})
    else: vals = np.array([float(x) for x in el], dtype=np.float64); ecl = [cls]
    dg = hashlib.sha256(vals.tobytes()).hexdigest()
    fast = len(calls) == 1 and calls[0] == DIM
    print(f"\nPROOF {UNIT} {ARM} jvm has_boxed_doubles {orig is not None} crossings {len(calls)} crossing_len {calls[0] if calls else 0} object {cls} n {n} elements {'+'.join(ecl)} values_sha256 {dg}", flush=True)
else:
    import arcadedb._native.database as nd
    rec = []; orig = nd.encode_params
    def spy(args_, binary=False):
        r = orig(args_, binary); rec.append(r); return r
    nd.encode_params = spy
    try: db.query("sql", sql, *args).to_list()
    finally: nd.encode_params = orig
    text, buf, count = rec[0] if rec and isinstance(rec[0], tuple) else (rec[0] if rec else "", None, 0)
    fast = '"BL"' in text and count == DIM and buf is not None and len(buf) == 4 * DIM
    bsha = hashlib.sha256(buf).hexdigest() if buf else "-"
    print(f"\nPROOF {UNIT} {ARM} native text_bytes {len(text)} side_buffer_bytes {len(buf) if buf else 0} floats {count} has_tag_BL {'\"BL\"' in text} values_sha256 {bsha}", flush=True)
want_fast = ARM == "B" and FORM in TREATED
if fast != want_fast: why.append(f"PATH arm {ARM} form {FORM}: fast path {'taken' if fast else 'NOT taken'}, expected {'taken' if want_fast else 'not taken'}")
try: db.close()
except Exception: pass
sig1 = sig(DB)
META = ("last-tx-id.bin", "statistics.json")   # the native engine rewrites these two small files (same size) on a read-only open: transaction counter and statistics, not data; they are named in the INFO line
strip = lambda sg: [(n, s, 0 if os.path.basename(n) in META else m) for n, s, m in sg]
touched = sorted({n for n, _, _ in set(sig1) ^ set(sig0)})
if strip(sig0) != strip(sig1): why.append("DBFILES changed by the read-only open: " + str(touched[:5]))
info("dbfiles touched by the open (metadata only, same size): " + (",".join(touched) or "none"))
info("dbfiles unchanged " + ("yes" if strip(sig0) == strip(sig1) else "NO") + f" sig {hashlib.sha256(repr([(n, s) for n, s, _ in sig0]).encode()).hexdigest()[:16]} files {len(sig0)}")
print(f"\nCHECK {'FAIL' if why else 'ok'} {UNIT}" + (": " + "; ".join(why)[:900] if why else ""), flush=True)

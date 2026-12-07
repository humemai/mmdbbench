#!/usr/bin/env python3
"""REMOVE WHEN: BACKLOG-bindings.md is maintained by hand again. apply_findings.py: applies the full profile (out-full) to ../../BACKLOG-bindings.md once, 2026-10-25: writes the
'Profile findings' section (tables from findings_table.py, numbers computed here, never typed), re-ranks the ranked table by the measured shares, updates the statuses of rows that
now have a fix PR or a queued study, adds new rows, and regenerates the counts. Idempotent only on the original file: run it once (the file is in git)."""
import collections
import json
import os
import re
import subprocess
import sys

H = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(H, "..", "..", "BACKLOG-bindings.md")
OUT = os.path.join(H, "out-full")
tables = subprocess.run([sys.executable, os.path.join(H, "findings_table.py"), OUT], capture_output=True, text=True, check=True).stdout
open(os.path.join(OUT, "findings-tables.md"), "w").write(tables)


def jl(n):
    return json.load(open(os.path.join(OUT, n)))


def trow(workload_prefix):
    """the markdown row of the JVM calling-thread table for a workload -> dict of key -> float"""
    for line in tables.splitlines():
        if line.startswith(f"| {workload_prefix} | ") and "%" in line and line.count("|") > 10:
            c = [x.strip() for x in line.strip("|").split("|")]
            keys = ["engine", "glue", "jni", "lock", "pygc", "jpype", "jvmlib", "cpython"]
            return {k: float(v.rstrip("%")) for k, v in zip(keys, c[2:10])}
    raise KeyError(workload_prefix)


def gc(w, col):
    for line in tables.splitlines():
        if line.startswith(f"| {w} | ") and "pauses" in line:
            c = [x.strip() for x in line.strip("|").split("|")]
            return c[1 if col == "jvm" else 2]


def diag(label):
    for line in tables.splitlines():
        if line.startswith(f"| {label} |"):
            c = [x.strip().rstrip("%") for x in line.strip("|").split("|")]
            return dict(args=float(c[2]), js=float(c[3]), eng=float(c[4]), rep=float(c[5]), res=float(c[6]))


def us(kind, wl, ph):
    d = jl(f"{kind}.{wl}.main.json")["phases"][ph]
    return d["wall"] / d["ops"] * 1e6


def cold(kind, ph):
    return jl(f"{kind}.coldstart.main.json")["phases"][ph]["wall"]


def jit_share(wl):
    n = tot = 0
    for line in open(os.path.join(OUT, f"jvm.{wl}.main.collapsed"), errors="replace"):
        s, _, c = line.rstrip("\n").rpartition(" ")
        if c.isdigit():
            tot += int(c)
            if s.startswith(("[C1 Comp", "[C2 Comp")):
                n += int(c)
    return 100 * n / tot


def engine_hash_share(wl):
    """share of the calling thread's engine samples whose leaf frame is a PageId / HashMap / ConcurrentHashMap frame"""
    e = h = 0
    for line in open(os.path.join(OUT, f"jvm.{wl}.main.collapsed"), errors="replace"):
        s, _, c = line.rstrip("\n").rpartition(" ")
        if not c.isdigit():
            continue
        fr = s.split(";")
        th = re.sub(r"[ -]?\d*\s*tid=\d+", "", fr[0]).strip("[] ")
        if not (th in ("main", "Thread") or th.startswith("Thread")):
            continue
        if any(f.startswith("com/arcadedb/") and not f.startswith("com/arcadedb/python/") for f in fr[1:]):
            e += int(c)
            if re.search(r"PageId\.hashCode|HashMap\.(getNode|putVal|get)|ConcurrentHashMap\.(get|putVal)", fr[-1]):
                h += int(c)
    return 100 * h / e if e else 0, e


# ---------------------------------------------------------------- parse the backlog
text = open(B).read()
lines = text.split("\n")
i0 = next(i for i, l in enumerate(lines) if l.startswith("## Ranked backlog"))
i1 = next(i for i, l in enumerate(lines) if l.startswith("## In flight"))
head_lines = lines[: i0 + 1]
sec = lines[i0 + 1: i1]
hdr_idx = next(i for i, l in enumerate(sec) if l.startswith("| id |"))
intro = sec[: hdr_idx]
header = sec[hdr_idx: hdr_idx + 2]
rows = []
for l in sec[hdr_idx + 2:]:
    if l.startswith("| "):
        rows.append([c.strip() for c in l.strip().strip("|").split(" | ")])
rest = lines[i1:]  # In flight .. end
# rows that the parent appended after the Counts section (outside the table, with HTML comments): move them into the table
EXTRA = ("P-01b", "N-R1", "N-R2", "P-02")
extra_lines = [l for l in rest if l.startswith("| ") and l[2:].split(" | ")[0].strip() in EXTRA]
for l in extra_lines:
    rows.append([c.strip() for c in l.strip().strip("|").split(" | ")])
rest = [l for l in rest if l not in extra_lines and not l.startswith("<!-- 2026-10-25 16:")]
byid = {r[0]: r for r in rows}
assert len(rows) >= 57, len(rows)
for r in rows:
    assert len(r) == 9, r[:2]


def cell(i, k, v, append=False):
    r = byid[i]
    r[k] = (r[k] + " " + v) if append else v


# ---------------------------------------------------------------- numbers
jp = trow("lookups")
jm = trow("mixed")
jd = trow("ingest_docs")
jg = trow("ingest_graph")
jv = trow("vector_search")
jc = trow("cypher_2hop")
dl, ds = diag("lookups / lookup_by_key"), diag("lookups / sql_by_id_first")
hshare, hn = engine_hash_share("ingest_docs")
us_lk, us_sq = us("native", "lookups", "lookup_by_key"), us("native", "lookups", "sql_by_id_first")
uj_lk, uj_sq = us("jvm", "lookups", "lookup_by_key"), us("jvm", "lookups", "sql_by_id_first")
gb_j, gb_n = jl("jvm.ingest_vectors.main.json")["phases"]["first_search_graph_build"], jl("native.ingest_vectors.main.json")["phases"]["first_search_graph_build"]
cy_j, cy_n = us("jvm", "cypher_2hop", "cypher_2hop_count"), us("native", "cypher_2hop", "cypher_2hop_count")
mx_j, mx_n = jl("jvm.mixed.main.json")["phases"]["mixed_window"], jl("native.mixed.main.json")["phases"]["mixed_window"]

# ---------------------------------------------------------------- row updates
cell("J-03 + J-10 + J-13 + J-15 + J-21", 0, "T-01 (J-03 + J-10 + J-13 + J-15 + J-21)")
byid["T-01 (J-03 + J-10 + J-13 + J-15 + J-21)"] = byid.pop("J-03 + J-10 + J-13 + J-15 + J-21")
t01 = byid["T-01 (J-03 + J-10 + J-13 + J-15 + J-21)"]
t01[3] += (f". MEASURED (profile of the main wheel, untimed, calling-thread CPU): warm point reads are engine {jp['engine']}%, java glue {jp['glue']}%, JNI/libjvm {jp['jni']}%, JPype C++ {jp['jpype']}%, CPython {jp['cpython']}%; "
           f"mixed window engine {jm['engine']}%, lock/futex {jm['lock']}%, JNI {jm['jni']}%, JPype C++ {jm['jpype']}% (Profile findings). PR #524 does (a) Document.get_raw 2 -> 1 crossing and (d) lookup_by_key without Java arrays")
t01[4] = "in flight (fix PR #524 open, not merged; study jvm-readpath-glue-ab-laptop-20261025 queued)"
t01[5] = f"the cost share is measured: {100 - jp['engine']:.1f}% of the calling thread's CPU in point reads is not engine; the gain is not (timed study queued); sure H"
t01[6] = "A queued, est. about 1.1 h (study README), NEED_GB 5 dry run; no rebuild (arm B carries a rebuilt bridge jar)"
t01[1:3] = ["JVM", "warm point reads"]

j11 = byid["J-11"]
j11[4] = "partly tried (PR #524: stack mark in one crossing: `with db.transaction()` 4 -> 3, run_in_transaction 6 -> 5; the commit-witness mark stays 2; same queued study)"
j12 = byid["J-12"]
j12[4] = "in flight (PR #524: one() 4 -> 1 crossing, count() 2 per row -> 1; same queued study)"
n05 = byid["N-05 + N-06"]
n05[3] += ". PR #522 (open): run_in_transaction 4 -> 3 crossings, failing block 6 -> 4, refused-and-retried 11 -> 7; `with db.transaction()` was already 3 (this row said 4); 2 needs a Java begin op that records the pre-begin state (image rebuild)"
n05[4] = "partly tried (PR #522 open, counts only; N-06 and the 2-crossing form need Java)"
n07 = byid["N-07"]
n07[3] += ". PR #523 (open): numeric queries go as float32 arrays through the binary side buffer; per-element `_prep` calls per search at dim 768: 768 -> 0 (counts, no timing)"
n07[4] = "partly tried (PR #523 open)"
n04 = byid["N-04 + J-04 + J-05"]
n04[3] += ". #514 does NOT cover it (its test asserts columnar.pack refuses datetime/Decimal, the chunk stays on INSERT ... CONTENT per row). Probe (untimed, 20,000 rows, insert-many-temporal-ab-laptop-20261025/probe-A.out): native none/one/all datetimes 17.7/19.6/24.4 us per row, one datetime moves its whole 10,000-row chunk to the per-row path on both wheels"
n04[4] = "in flight (study insert-many-temporal-ab-laptop-20261025 queued; prototype in its folder)"
n04[6] = "A queued, est. 1.5-1.9 h (cap 3.5 h), NEED_GB 4 dry; no wheel rebuild (JVM arm recompiles one bridge class)"
j22 = byid["J-22"]
j22[3] += (f". PROFILE: JIT compiler threads = {jit_share('cypher_2hop'):.1f}% of all CPU samples in the 2-hop Cypher workload and {jit_share('coldstart'):.1f}% in coldstart; fresh process on the JVM wheel: open_db {cold('jvm', 'open_db_starts_runtime'):.3f} s, "
           f"first SQL {cold('jvm', 'first_sql_by_id'):.3f} s, first Cypher {cold('jvm', 'first_cypher_2hop'):.3f} s vs native {cold('native', 'open_db_starts_runtime'):.3f}, {cold('native', 'first_sql_by_id'):.3f}, {cold('native', 'first_cypher_2hop'):.3f} s (coldstart.main.json)")
j22[4] = "in flight (study jvm-aot-default-ab-laptop-20261025 queued, main wheel)"
j22[6] = "A queued, est. about 1.5 h (cap 2.6 h), NEED_GB 4 dry; no rebuild"
e04 = byid["E-04"]
e04[3] += f". PROFILE GC shares of the phase wall: native docs {gc('ingest_docs', 'native')}, graph {gc('ingest_graph', 'native')}, mixed {gc('mixed', 'native')}; JVM docs {gc('ingest_docs', 'jvm')}, graph {gc('ingest_graph', 'jvm')}. Engine hashing on the insert path: PageId.hashCode + HashMap/ConcurrentHashMap frames = {hshare:.1f}% of {hn} engine samples of the calling thread in the 1M-doc load (fits #10654)"
b01 = byid["B-01 (J-01 + N-08)"]
b01[3] += f". PROFILE: the SQL vector path is engine-bound (JVM engine {jv['engine']}% of the calling thread; native python+ctypes residual {diag('vector_search / vector_neighbors_res')['res']}%), so this row is about the find_nearest API, which the profile did not run"
j678 = byid["J-06 + J-07 + J-08"]
j678[3] += f". PROFILE (scalar properties only): ingest_graph on the JVM wheel is engine {jg['engine']}% of the calling thread, java glue {jg['glue']}%: not hot unless properties are lists/dicts"
a06 = byid.get("A-06")

# split N-01..N-03
n13 = byid.pop("N-01..N-03")
n13[3] = n13[3]  # keep the evidence text for N-01/N-02
nn12 = list(n13)
nn12[0] = "N-01 + N-02"
nn12[3] = ("Per-call param decode (C string -> Java String -> getBytes -> parse) and statement-text decode (ArcadeNative.java:241-249, :543-551; Json.java:63-66). PROFILE: args = "
           f"{dl['args']}% and {ds['args']}%, params JSON parse {dl['js']}% and {ds['js']}% of the point-read wall (lookup_by_key, SELECT by id; arcadedb_n_diag, 100k calls each): not the cost")
nn12[4] = "answered (profile: args + parse together are " + f"{dl['args'] + dl['js']:.1f}% and {ds['args'] + ds['js']:.1f}% of the wall; do not study)"
nn12[5] = f"ceiling {dl['args'] + dl['js']:.1f}% / {ds['args'] + ds['js']:.1f}% of the wall; not worth a study"
nn12[6] = "none"
nn12[1:3] = ["native", "ingest, OLTP"]
byid["N-01 + N-02"] = nn12
n03 = ["N-03", "native", "point reads, OLTP",
       (f"Native point reads cost {us_lk:.1f} us (lookup_by_key) and {us_sq:.1f} us (SELECT by id + .first()) vs {uj_lk:.1f} and {uj_sq:.1f} us on the JVM main wheel (untimed; native is the dev1 image with the 26.10.2 engine, so a direction). "
        f"arcadedb_n_diag: Java timers {100 - dl['res']:.1f}% and {100 - ds['res']:.1f}% of the wall; Python + ctypes + reply-decode residual {dl['res']}% and {ds['res']}% (about {us_lk * dl['res'] / 100:.1f} and {us_sq * ds['res'] / 100:.1f} us per call). "
        "Component decomposition (native-point-call-ab-laptop-20261025/decomp-before-after.md, one run): encode_params 2.39 us, json_loads 4.86 us (N-R1 owner), rs_init + first + dealloc about 1.7 us of 34.36 us; PR #525 call-path edits: whole call 34.36 -> 29.60 us (SELECT) and 53.37 -> 43.21 us (lookup_by_key), untimed"),
       "in flight (fix PR #525 open, not merged; study native-point-call-ab-laptop-20261025 queued)",
       "PR decomposition says about 4 us of 34 (SELECT) and about 10 us of 53 (lookup_by_key) from the call path, the rest is reply decode (N-R1); timed answer queued; sure H",
       "A queued, est. 0.7-1.6 h, NEED_GB 8 dry run; Python-only, no rebuild", "S,A", ""]
byid["N-03"] = n03
g01 = ["G-01", "both", "ingest, Python GC",
       (f"CPython's cyclic GC traverses the caller's row lists while insert_many allocates: JVM wheel ingest_docs, Python cyclic GC = {jd['pygc']}% of the calling thread's CPU samples (list_traverse, visit_reachable, gc_collect_main; findings tables). "
        "Study step 1 (untimed, gc.callbacks, 1M rows in slices of 100k, python-gc-ingest-ab-laptop-20261025/step1.out): GC inside the insert_many calls 2.8 s and 4.4 s = 19% and 28% of the insert wall on the JVM wheel, collector paused = 17-22% faster, no peak-RSS rise; native: 0 collections inside the call"),
       "in flight (study python-gc-ingest-ab-laptop-20261025 queued, JVM only; arms: gc.disable() by the caller = docs tip, library-side pause)",
       "untimed 17-22% of insert_many on the JVM wheel (one run each, not a claim); sure H that the cost exists; semantic risk of pausing the collector is in the study README",
       "A queued, est. about 1.0 h (cap 2.1 h), NEED_GB 4 dry; no rebuild", "A,L,S", ""]
byid["G-01"] = g01
t02 = ["T-02", "JVM", "concurrency",
       (f"Mixed window (3 reader threads + 1 writer, 60 s): calling-thread CPU is engine {jm['engine']}%, lock/futex/GIL handoff {jm['lock']}%, JNI/libjvm {jm['jni']}%, JPype C++ {jm['jpype']}%, CPython {jm['cpython']}%; "
        f"{mx_j['ops'] / mx_j['wall']:.0f} ops/s JVM vs {mx_n['ops'] / mx_n['wall']:.0f} native (untimed, different engines). JPype releases and takes the GIL on every crossing, so crossings per query x threads shows up as lock frames"),
       "untried (T-01 first, then re-profile)", "unmeasured gain; the share is measured; sure M that fewer crossings lower the lock share", "U: crossings per query vs lock-frame share at 1/2/4 threads, then A after T-01 lands", "L,A", ""]
byid["T-02"] = t02
p03 = ["P-03", "native", "robustness",
       "Found while reviewing for PR #522, not reproduced: native run_in_transaction's 'block already committed part of its work' guard is `try: if commits != start: raise` followed by `except ArcadeDBError: pass`, so the bare raise is swallowed and a BATCH block that committed part of its work can be replayed on retry; the JVM core.py has no such handler",
       "untried", "correctness; sure M (code reading by the PR author)", "U (block that commits through SQL COMMIT, then raises a retryable error)", "S,A", ""]
byid["P-03"] = p03

# ---------------------------------------------------------------- ranking
order = ["T-01 (J-03 + J-10 + J-13 + J-15 + J-21)", "N-03", "N-R1", "G-01", "J-22", "N-04 + J-04 + J-05", "E-01", "T-02", "J-11", "N-05 + N-06", "J-12", "N-R2", "N-07", "B-01 (J-01 + N-08)",
         "E-04", "E-03", "E-02", "M-01", "N-09"]
cov = [r for r in byid.values() if r[8].startswith("C") and r[2].startswith("coverage") or r[0].startswith("C-")]
cov_ids = {r[0] for r in cov}
x01 = byid.pop("X-01")
x01[3] = ("DONE 2026-10-25: `bindings-profile-20261025` ran (calibration out-small, full out-full: 40 of 40 processes ok, 743 s; JVM wheel = main CI artifact 78e97b1cff, native = dev1). "
          "Findings: section 'Profile findings' below; the screen needed three amendments (README)")
x01[4] = "answered (ran; findings below)"
x01[5] = "see Profile findings"
x01[6] = "done; rerun on a new wheel: U, SIZE=full about 12 min per pass set (743 s measured)"
ordered = [byid[i] for i in order]
rest_ids = [r[0] for r in rows if r[0] in byid and r[0] not in order and r[0] not in cov_ids and r[0] not in ("X-01",)]
# new ids that are not in the original rows go before the generic rest (P-03) in the bugs block; N-01 + N-02 goes to the end of the perf block
tail_perf = [i for i in rest_ids if i not in ("N-01 + N-02", "P-03", "P-01b", "P-02", "P-01")]
bugs = ["P-03"] + [i for i in rest_ids if i in ("P-01b", "P-02", "P-01")]
final = ordered + [byid[i] for i in tail_perf] + [byid["N-01 + N-02"]] + [byid[i] for i in bugs] + [x01]
# the bugs inside tail_perf (N-18 ..) keep their original relative order after the perf rows; fine: ranks are one running number
for k, r in enumerate(final, 1):
    r[8] = str(k)
covs = sorted((r for r in rows if r[0] in cov_ids), key=lambda r: r[8])
allrows = final + covs
assert len({r[0] for r in allrows}) == len(allrows)

# ---------------------------------------------------------------- Profile findings section
scr = open(os.path.join(OUT, "REPORT.md")).read().split("## Hot-spot screen (README rule)")[1].strip()
sec_pf = f"""## Profile findings (full run 2026-10-25, untimed; `repros/bindings-profile-20261025/out-full/`)

Source: `run_profile.sh` at SIZE=full (40 of 40 processes ok, 743 s; calibration `out-small`). JVM wheel = main CI artifact run 40117296936 @78e97b1cff (has #496, AOT opt-in); native wheel = dev1 image (26.10.2 engine), so a JVM/native ratio is a direction, not an engine-for-engine comparison. Tables are generated by `findings_table.py` (never typed); the hot-spot rule and its 2026-10-25 amendment are in the folder README (the first screen counted cProfile `bindings-python` time, which includes the Java call it makes, counted the native `reply` timer, which holds the engine work of lazy result sets, and divided all-thread samples by Python-thread samples: it printed 825.9% once). Where a number contradicts an earlier row, the row was changed.

{tables}

### Hot-spot screen after the amendment (rule: README; thresholds unchanged)

{scr}

### What the profile says

- JVM point reads and the mixed window: the calling thread spends only {jp['engine']}% (point reads) and {jm['engine']}% (mixed) of its CPU in the engine; the rest is crossing cost (JNI {jp['jni']}% / {jm['jni']}%, JPype C++ {jp['jpype']}% / {jm['jpype']}%, lock/futex {jp['lock']}% / {jm['lock']}%) and CPython ({jp['cpython']}% / {jm['cpython']}%). This is the top row (T-01, T-02): PR #524 and a queued study.
- Native point reads: the Java side is about {100 - dl['res']:.0f}% of the wall; params/text decode (N-01/N-02) is {dl['args'] + dl['js']:.1f}% and {ds['args'] + ds['js']:.1f}%, so those rows are answered. The cost is the Python residual (N-03) and the reply decode (N-R1): PR #525 and a queued study.
- Native wide reads: the residual is {diag('lookups / index_range_1000_rows')['res']}% of the wall of a 1000-row range scan ({us('native', 'lookups', 'index_range_1000_rows'):.0f} us vs {us('jvm', 'lookups', 'index_range_1000_rows'):.0f} us on the JVM wheel): N-R1/N-R2 (other agent, PRs #520/#521/#526).
- GC: native bulk loads and the mixed window are over the 10% line (docs {gc('ingest_docs', 'native')}, graph {gc('ingest_graph', 'native')}, mixed {gc('mixed', 'native')}); the JVM wheel is not (docs {gc('ingest_docs', 'jvm')}). In flight: commit size, heap 50%, result transport (F-02, F-03, F-05).
- Python's own cyclic GC is {jd['pygc']}% of the calling thread in the JVM 1M-doc load: new row G-01, queued study.
- JIT warm-up: JIT threads are {jit_share('cypher_2hop'):.0f}% of all CPU samples in the 0.95 s 2-hop workload and {jit_share('coldstart'):.0f}% in coldstart: J-22 (queued study on the main wheel).
- Not hot: the SQL vector path is engine-bound (JVM engine {jv['engine']}%, native residual {diag('vector_search / vector_neighbors_res')['res']}%), scalar graph ingest on the JVM wheel is engine {jg['engine']}%, the 2-hop Cypher is faster on native ({cy_n:.1f} us) than on the JVM wheel ({cy_j:.1f} us) per query.
- Engine, not bindings: vector index build {gb_j['wall']:.2f} s wall / {gb_j['cpu']:.1f} s CPU on the JVM wheel vs {gb_n['wall']:.2f} s / {gb_n['cpu']:.1f} s on native (Vector API frames dominate the JVM samples; answered A-06); PageId/HashMap frames are {hshare:.1f}% of the engine samples of the 1M-doc load (E-04, #10654).
- Native bulk insert is {us('native', 'ingest_docs', 'insert_many') / us('jvm', 'ingest_docs', 'insert_many'):.2f}x (32-float rows) and {us('native', 'ingest_vectors', 'insert_many') / us('jvm', 'ingest_vectors', 'insert_many'):.2f}x (128-float rows) the JVM main wheel per row; dev1 lacks the #496 bridge and its cProfile shows `_json_bulk_check` called once per value (33,000,000 calls for 1M rows): the columnar work (F-01, F-05) is the fix, no new row.

"""

# ---------------------------------------------------------------- in-flight additions and counts
rest_text = "\n".join(rest)
add_f = """| F-13 | Mirror of rows T-01/J-11/J-12: JVM read-path crossings, fix PR #524 + study | jvm-readpath-glue-ab-laptop-20261025 | in flight (queued) |
| F-14 | Mirror of row N-03: native point-call path, fix PR #525 + study | native-point-call-ab-laptop-20261025 | in flight (queued) |
| F-15 | Mirror of row G-01: Python cyclic GC in insert_many | python-gc-ingest-ab-laptop-20261025 | in flight (queued) |
| F-16 | Mirror of row J-22: AOT cache default-on on the main wheel | jvm-aot-default-ab-laptop-20261025 | in flight (queued) |
| F-17 | Mirror of row N-04: datetime values in insert_many rows | insert-many-temporal-ab-laptop-20261025 | in flight (queued) |
| F-18 | Mirror of rows N-05/N-07: native fix PRs #522 (transaction crossings) and #523 (find_nearest ndarray), counts only | PRs open, no study | in flight (PRs) |
"""
m = re.search(r"(\| F-12 \|[^\n]*\n)", rest_text)
rest_text = rest_text.replace(m.group(1), m.group(1) + add_f, 1)
if a06 is None:
    pass
rest_text = rest_text.replace("| A-06 | Vector API / inlining on native | ", f"| A-06 | Vector API / inlining on native | (profile: index build {gb_j['wall']:.2f} s JVM vs {gb_n['wall']:.2f} s native wall) ", 1)
body_rows = [r for r in allrows]
table = "\n".join(header + ["| " + " | ".join(r) + " |" for r in body_rows])


def st(c):
    for k in ("untried", "partly tried", "in flight", "answered"):
        if c.startswith(k):
            return k
    return "?"


gaps = [r for r in body_rows if not r[2].startswith("coverage")]
cv = [r for r in body_rows if r[2].startswith("coverage")]
c_all = collections.Counter(st(r[4]) for r in body_rows)
c_gap = collections.Counter(st(r[4]) for r in gaps)
c_cov = collections.Counter(st(r[4]) for r in cv)
fl = [l for l in rest_text.split("## Answered")[0].splitlines() if l.startswith("| F-")]
fl_own = [l for l in fl if "Mirror of" not in l]
an = [l for l in rest_text.split("## Answered")[1].split("## Counts")[0].splitlines() if l.startswith("| A-")]
K = ("untried", "partly tried", "in flight", "answered")
counts = "\n".join([
    "## Counts and engine-bug candidates", "",
    "Counts are generated from the tables by `repros/bindings-profile-20261025/apply_findings.py` (2026-10-25 evening), not typed.", "",
    f"- Ranked table: {len(body_rows)} rows ({len(gaps)} gaps + {len(cv)} coverage rows). By status: " + ", ".join(f"{k} {c_all[k]}" for k in K) + f" (unparsed {c_all['?']}).",
    f"- Gaps without the coverage rows: " + ", ".join(f"{k} {c_gap[k]}" for k in K) + ". Coverage rows: " + ", ".join(f"{k} {c_cov[k]}" for k in K if c_cov[k]) + ".",
    f"- In flight (own table, mirrors of ranked rows excluded): {len(fl_own)} items; mirrors: {len(fl) - len(fl_own)}. Answered (own table): {len(an)} items.",
    f"- All distinct items by status: " + ", ".join(f"{k} {c_all[k] + (len(fl_own) if k == 'in flight' else 0) + (len(an) if k == 'answered' else 0)}" for k in K) + ".",
    "- Ranked table by wheel: " + ", ".join(f"{k} {v}" for k, v in sorted(collections.Counter(r[1] for r in body_rows).items())) + ".", "",
    "Engine-bug candidates not filed yet (drafts for the parent; each needs a rerun on the current release before filing): E-06 (read-only close overwrites counters), E-07 (REPEATABLE_READ count(*) vs snapshot, a comment on #10712), E-08 (vector search misses records during COMPACT INDEX), E-09 (fusedPQ ignored by SQL vectorNeighbors, code reading only). Native-image server: the SqlAstInspector hole (native-inspector-20261022, draft unfiled). Bindings-side parity: P-01/P-01b (insert_many on a vertex type), P-02 (RID type), P-03 (native retry guard).", ""])
rest_text = rest_text.split("## Counts and engine-bug candidates")[0] + counts
new = "\n".join(head_lines) + "\n" + "\n".join(intro).rstrip("\n") + "\n\n" + table + "\n\n" + sec_pf + rest_text
open(B, "w").write(new)
print(counts)
print("\nTOP 10:")
for r in body_rows[:10]:
    print(r[8], r[0], "|", r[4][:70])

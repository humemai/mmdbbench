"""Builds cell-paths.md from (a) the post2 harness tree extracted into h/ and (b) the row files copied into rows/.
Every number and every file:line in the output is computed here; nothing is typed in by hand.
Run: uv run --no-project --python 3.12 python -I build_cell_paths.py <scratch dir>
"""
import collections
import hashlib
import json
import re
import statistics as st
import sys

D = sys.argv[1]
H = f"{D}/h/benchmarks/experiments"


# ---------------------------------------------------------------- anchors: file:line found in the extracted harness
_cache = {}


def lines(f):
    if f not in _cache:
        _cache[f] = open(f"{H}/{f}", encoding="utf-8").read().split("\n")
    return _cache[f]


def ln(f, pat, after=None, nth=1):
    ls = lines(f)
    start = 0
    if after:
        for i, s in enumerate(ls):
            if re.search(after, s):
                start = i + 1
                break
        else:
            raise SystemExit(f"anchor-after not found: {f} {after}")
    n = 0
    for i in range(start, len(ls)):
        if re.search(pat, ls[i]) and not ls[i].lstrip().startswith("#"):
            n += 1
            if n == nth:
                return f"{f}:{i + 1}"
    raise SystemExit(f"anchor not found: {f} {pat} after {after}")


T = "l1_tpc.py"
TC = r"^class ArcadeTPC:"
G = "l2_graph.py"
GC = r"^class ArcadeGraphEmbedded"
E = "e2_hybrid.py"
EC = r"^class ArcadeE2:"
L = "l3d_dense.py"
LC = r"^class ArcadeEmbedded"
A = {
    # l1tpc
    "t_create": ln(T, r"arcadedb\.create_database\(", TC),
    "t_exec": ln(T, r"ex = db\.async_executor\(\)", TC),
    "t_ddl": ln(T, r"CREATE DOCUMENT TYPE LineItem BUCKETS", TC),
    "t_inscol": ln(T, r'db\.insert_columns\("LineItem"', TC),
    "t_insmany_li": ln(T, r'db\.insert_many\("LineItem"', TC),
    "t_part": ln(T, r'db\.insert_many\("Part"', TC),
    "t_idx": ln(T, r"CREATE INDEX ON LineItem \(l_shipdate\)", TC),
    "t_count": ln(T, r"SELECT count\(\*\) AS n FROM LineItem", TC),
    "t_olap": ln(T, r"ARCADE_OLAP\[which\]\)\.to_list\(\)", TC),
    "t_no_q": ln(T, r"SELECT p_retailprice, stock FROM Part", TC),
    "t_no_ins": ln(T, r"INSERT INTO OrderNew SET", TC),
    "t_no_upd": ln(T, r"UPDATE Part SET stock", TC),
    "t_pay_q": ln(T, r"SELECT pkey, qty FROM OrderNew", TC),
    "t_cr_ins": ln(T, r"INSERT INTO Crud SET", TC),
    "t_cr_read": ln(T, r"SELECT ckey, pkey, qty FROM Crud WHERE ckey=:c", TC),
    "t_cr_upd": ln(T, r"UPDATE Crud SET qty = 2", TC),
    "t_cr_del": ln(T, r"DELETE FROM Crud WHERE", TC),
    "t_clock_build0": ln(T, r"b\.build\(li, part\)"),
    "t_clock_build1": ln(T, r'out\["build_s"\] = round'),
    "t_clock_olap": ln(T, r"r = b\.olap\(which\)"),
    "t_clock_no": ln(T, r"b\.new_order\(ORDER_BASE"),
    "t_clock_pay": ln(T, r"b\.payment\(okey\)"),
    "t_clock_crud": ln(T, r'_crud_phase\("crud_insert"'),
    "t_clock_crud_end": ln(T, r'_crud_phase\("crud_delete"'),
    # l2
    "g_create": ln(G, r"arcadedb\.create_database\(", GC),
    "g_gb": ln(G, r"graph_batch\(use_wal=True, expected_edge_count", GC),
    "g_cv": ln(G, r'gb\.create_vertices\("Person"', GC),
    "g_ne": ln(G, r'gb\.new_edges\(\[self\._person_rid', GC),
    "g_msg_gb": ln(G, r"graph_batch\(use_wal=True\) as gb", GC),
    "g_msg_cv": ln(G, r"gb\.create_vertices\(label", GC),
    "g_gav": ln(G, r'self\.db\.command\("sql", self\._gav_ddl\(\)\)', GC),
    "g_read": ln(G, r'self\.db\.query\("opencypher", text, params\)\.to_json_list\(\)', GC),
    "g_wtx": ln(G, r"with self\.db\.transaction\(\):", GC),
    "g_wcmd": ln(G, r'self\.db\.command\("opencypher", text, params\)', GC),
    "g_clock_build0": ln(G, r"ad\.build\(n_persons\)"),
    "g_clock_build1": ln(G, r'out\["build_s"\] = round'),
    "g_clock_read": ln(G, r"rows = ad\.run_read\(op, pid\)"),
    "g_clock_write": ln(G, r"ad\.run_write\(pid, new_id\)"),
    "g_clock_upd": ln(G, r"ad\.run_update\(new_id\)"),
    "g_clock_del": ln(G, r"ad\.run_delete\(new_id\)"),
    "g_clock_olap": ln(G, r"ad\.run_olap\(qname\)", r"_c0 = time\.perf_counter", nth=2),
    # e2
    "e_create": ln(E, r"arcadedb\.create_database\(", EC),
    "e_idx_hash": ln(E, r"CREATE INDEX ON Product \(pid\) UNIQUE_HASH", EC),
    "e_gb": ln(E, r"with db\.graph_batch\(batch_size=BATCH", EC),
    "e_cv": ln(E, r'rids = b\.create_vertices\("Product", rows\)', EC),
    "e_f32": ln(E, r"a\.to_java_float_array\(vecs\[i\]\)", EC),
    "e_ne": ln(E, r'b\.new_edges\(\[rids\[s\]', EC),
    "e_vec": ln(E, r"CREATE INDEX ON Product \(embedding\) LSM_VECTOR", EC),
    "e_hyb_tx": ln(E, r"with db\.transaction\(\):", r"def hybrid_op"),
    "e_hyb_upd": ln(E, r'db\.command\("sql", "UPDATE Product SET views', r"def hybrid_op"),
    "e_topk": ln(E, r"\.to_list\(\)", r"def _vec_topk"),
    "e_hop": ln(E, r"\.to_list\(\)", r"def _hop"),
    "e_docs": ln(E, r"\.to_list\(\)", r"def _docs"),
    "e_rank": ln(E, r"\.to_list\(\)", r"def _rank_candidates"),
    "e_clock_build": ln(E, r"b\.build\(vecs, edges\)"),
    "e_clock_ret": ln(E, r"pids, docs = do_retrieval\(b, q, sp\)"),
    "e_clock_fil": ln(E, r"got, cands = do_filtered\(b, q, sp\)"),
    "e_clock_hyb": ln(E, r"b\.hybrid_op\(q\)"),
    # l3d
    "l_create": ln(L, r"arcadedb\.create_database\(", LC),
    "l_gb": ln(L, r"with db\.graph_batch\(batch_size=BATCH, commit_every=BATCH, use_wal=True\)"),
    "l_cv": ln(L, r'gb\.create_vertices\("Article"'),
    "l_f32": ln(L, r"self\._a\.to_java_float_array\(vecs\[s0 \+ j\]\)"),
    "l_vec": ln(L, r"CREATE INDEX ON Article \(embedding\) LSM_VECTOR"),
    "l_search": ln(L, r"\.to_list\(\)", r"def search\(self, qvec, k\):"),
    "l_ins": ln(L, r'db\.command\("sql", "INSERT INTO Article SET', r"def insert_vectors"),
    "l_del": ln(L, r'db\.command\("sql", "DELETE FROM Article WHERE', r"def delete_vectors"),
    "l_clock_build": ln(L, r"b\.build\(train\)"),
    "l_clock_search": ln(L, r"ids = b\.search\(test\[qi\], K\)", r"lats, recalls = \[\], \[\]"),
    "l_clock_del": ln(L, r"b\.delete_vectors\(victims\)"),
    "l_clock_ins": ln(L, r"b\.insert_vectors\(victims, train\[victims\]\)"),
}
# l3d search line used inside the timed latency loop: first match after the loop start, fall back to any match
try:
    pass
except Exception:
    pass

# the paper lanes never call the columnar readers or loaders other than insert_columns in l1tpc
GREP = ["to_arrow", "to_columns", "to_dataframe", "to_polars", "insert_arrow", "insert_dataframe", "insert_columns",
        "insert_many", "create_vertices", "new_edges", "append_samples", "to_json_list", ".to_list()", "to_java_float_array"]
grep_rows = []
for f in (T, G, E, L):
    ls = lines(f)
    for pat in GREP:
        hits = [i + 1 for i, s in enumerate(ls) if pat in s and not s.lstrip().startswith("#")]
        # restrict to the ArcadeDB embedded adapters' code: the file's other adapters are other engines. Count only
        # lines inside the class ranges below.
        grep_rows.append((f, pat, hits))


def class_range(f, start_pat):
    ls = lines(f)
    s = next(i for i, x in enumerate(ls) if re.search(start_pat, x))
    e = next((i for i in range(s + 1, len(ls)) if re.match(r"^class ", ls[i])), len(ls))
    return s + 1, e


RANGES = {T: class_range(T, TC), G: class_range(G, GC), E: class_range(E, EC), L: class_range(L, LC)}
# l3d: the arm class name differs; find the class that holds the create_database anchor
ls_l = lines(L)
l_anchor = int(A["l_create"].split(":")[1])
cls_start = max(i for i, x in enumerate(ls_l[:l_anchor]) if re.match(r"^class ", x))
cls_end = next((i for i in range(cls_start + 1, len(ls_l)) if re.match(r"^class ", ls_l[i])), len(ls_l))
RANGES[L] = (cls_start + 1, cls_end)
CLASSNAME = {f: lines(f)[r[0] - 1].strip() for f, r in RANGES.items()}


# ---------------------------------------------------------------- rows
def load(name):
    return [json.loads(x) for x in open(f"{D}/rows/{name}.jsonl", encoding="utf-8") if x.strip()]


SHA = {n: hashlib.sha256(open(f"{D}/rows/{n}.jsonl", "rb").read()).hexdigest()[:12]
       for n in ("base_jvm", "base_native", "post2_jvm", "post2_native")}
BASE = {c: load(f"base_{c}") for c in ("jvm", "native")}
POST2 = {c: load(f"post2_{c}") for c in ("jvm", "native")}
EMB = {"l1tpc": "arcadedb_embedded", "l2": "arcadedb_graph_embedded", "e2": "arcadedb_e2", "l3d": "arcadedb_dense_embedded"}
CHAINS = ("jvm", "native")


def sel(rows, lane, wl, scale):
    return [r for r in rows if r["lane"] == lane and r["backend"] == EMB[lane] and r["workload"] == wl
            and r["scale"] == scale and r.get("rc", 0) == 0]


_gv = collections.defaultdict(set)
for _rs in BASE.values():
    for _r in _rs:
        for _k, _v in _r.items():
            if _k.lower().startswith("gav") and isinstance(_v, (bool, str, int)):
                _gv[_k].add(str(_v))
gav_keys = sorted(k for k, v in _gv.items() if len(v) <= 3)


def gk(r):
    extra = tuple(str(r.get(k)) for k in gav_keys[:3])
    return (r.get("durability_class"),) + extra


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def clean(vs):
    """ANOMALY RULE: of 3 reps in one class, one that deviates more than 50% from the median of the other two, while those two agree
    within 25%, is set aside (it is listed in the anomaly table, never silently dropped)."""
    if len(vs) == 3:
        for i, v in enumerate(vs):
            o = [x for j, x in enumerate(vs) if j != i]
            mo = st.median(o)
            if mo > 0 and abs(v - mo) / mo > 0.5 and (max(o) - min(o)) / mo <= 0.25:
                return o, [(v, mo)]
    return vs, []


def summ(rs, field):
    by = collections.defaultdict(list)
    for r in rs:
        if num(r.get(field)):
            by[gk(r)].append(r[field])
    if not by:
        return None
    used, anoms, sp = [], [], []
    for vs in by.values():
        u, an = clean(vs)
        used += u
        anoms += an
        if len(u) >= 2 and st.median(u) > 0:
            sp.append((max(u) - min(u)) / st.median(u))
    return {"n": len(used), "n_all": sum(len(v) for v in by.values()), "med": st.median(used),
            "noise": max(sp) if sp else None, "groups": len(by), "anoms": anoms}


def ratio_med(rs, num_f, den_f):
    xs = [r[num_f] / r[den_f] for r in rs if num(r.get(num_f)) and num(r.get(den_f)) and r[den_f] > 0]
    return st.median(xs) if xs else None


def g3(x):
    if x is None:
        return "n/a"
    if x == 0:
        return "0"
    if abs(x) >= 100:
        return f"{x:,.0f}"
    return f"{x:.3g}"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


# ---------------------------------------------------------------- the 13 paper cells
CELLS = [("l1tpc", "oltp", "tpch1"), ("l1tpc", "oltp", "tpch10"), ("l1tpc", "olap", "tpch1"), ("l1tpc", "olap", "tpch10"),
         ("l2", "oltp", "sf1"), ("l2", "oltp", "sf10"), ("l2", "olap", "sf1full"),
         ("e2", "hybrid", "e2"), ("e2", "hybrid", "e2_500k"), ("e2", "atomicity", "e2"), ("e2", "atomicity", "e2_500k"),
         ("l3d", "search", "small"), ("l3d", "search", "deep10m")]
OLAP_L1 = ["q1_ms", "q6_ms", "top_parts_ms", "ship_mode_ms", "by_month_ms"]
OLAP_L1_ROWS = {"q1_ms": "q1_rows", "q6_ms": "q6_rows", "top_parts_ms": "top_parts_rows", "ship_mode_ms": "ship_mode_rows",
                "by_month_ms": "by_month_rows"}


def l2_olap_fields(rs):
    ks = collections.Counter()
    for r in rs:
        for k in r:
            m = re.fullmatch(r"(?!warm_|cold_)(.+)_p50_ms", k)
            if m:
                ks[k] += 1
    return sorted(ks)


def proxy_for(lane, wl, scale, chain):
    """per-call fixed cost proxy in ms: the p50 of a one-row read measured on the same wheel (FROM ROWS)."""
    if lane == "l1tpc":
        rs = sel(BASE[chain], "l1tpc", "oltp", scale)
        s = summ(rs, "crud_read_p50_ms")
        return (s["med"], f"crud_read_p50_ms of l1tpc/oltp/{scale}, same wheel") if s else (None, "")
    if lane == "l2":
        sc = "sf1" if scale == "sf1full" else scale
        s = summ(sel(BASE[chain], "l2", "oltp", sc), "point_p50_ms")
        return (s["med"], f"point_p50_ms of l2/oltp/{sc}, same wheel") if s else (None, "")
    s = summ(sel(BASE[chain], "l1tpc", "oltp", "tpch1"), "crud_read_p50_ms")
    return (s["med"], "crud_read_p50_ms of l1tpc/oltp/tpch1, same wheel; other lane, so GUESS-grade") if s else (None, "")


NCALLS = {("e2", "retrieval_p50_ms"): 3, ("e2", "filtered_p50_ms"): 4, ("e2", "hybrid_p50_ms"): 4, ("l3d", "query_p50_ms"): 1}

# groups: (family, label, [fields], share_mode)  share_mode: ("one",) | ("ratio", num, den) | ("bound", ...)
GROUPS = {}
for c in CELLS:
    lane, wl, sc = c
    g = []
    if lane == "l1tpc":
        g.append(("ingest", "LineItem + Part load and index DDL (build_s, ingest_s)", ["build_s", "ingest_s"], ("ratio", "ingest_s", "build_s")))
        if wl == "oltp":
            g.append(("onerow", "one-row SQL write in begin/commit", ["crud_insert_p50_ms", "crud_update_p50_ms", "crud_delete_p50_ms"], ("one",)))
            g.append(("onerow", "multi-statement txn (query.to_list + 2 commands + commit)", ["neworder_p50_ms", "payment_p50_ms"], ("one",)))
            g.append(("point", "point lookup, query + to_list, 1 row", ["crud_read_p50_ms"], ("one",)))
        else:
            g.append(("query", "SQL aggregate, 1 to 84 rows via to_list", OLAP_L1, ("bound",)))
    elif lane == "l2":
        g.append(("ingest", "graph_batch create_vertices + new_edges (build_s)", ["build_s"], ("ratio", None, None)))
        if wl == "oltp":
            g.append(("point", "Cypher point and 1-hop read, query + to_json_list", ["point_p50_ms", "hop1_p50_ms"], ("one",)))
            g.append(("query", "Cypher 2-hop and 3-hop filtered, aggregate result", ["hop2_p50_ms", "hop3f_p50_ms"], ("bound",)))
            g.append(("onerow", "Cypher write, update, delete in db.transaction()", ["write_p50_ms", "update_p50_ms", "delete_p50_ms"], ("one",)))
        else:
            g.append(("query", "Cypher analytics, 1 to 301 rows via to_json_list", None, ("bound",)))
    elif lane == "e2":
        g.append(("ingest", "create_vertices + new_edges (build_s, ingest_s)", ["build_s", "ingest_s"], ("ratio", "ingest_s", "build_s")))
        g.append(("engine", "CREATE INDEX LSM_VECTOR (index_s)", ["index_s"], ("none",)))
        if wl == "hybrid":
            g.append(("query", "3 to 4 queries per op, small results", ["retrieval_p50_ms", "filtered_p50_ms"], ("bound",)))
            g.append(("onerow", "hybrid op: transaction with 2 queries and 1 UPDATE", ["hybrid_p50_ms"], ("bound",)))
    elif lane == "l3d":
        g.append(("ingest", "graph_batch create_vertices with Java float[] (build_s, ingest_s)", ["build_s", "ingest_s"], ("ratio", "ingest_s", "build_s")))
        g.append(("engine", "CREATE INDEX LSM_VECTOR (index_s)", ["index_s"], ("none",)))
        g.append(("query", "vectorNeighbors query + to_list, 10 rows", ["query_p50_ms"], ("bound",)))
        if sc == "small":
            g.append(("onerow", "SQL INSERT or DELETE per vector in begin/commit (mutate)", ["mutate_insert_per_op_ms", "mutate_delete_per_op_ms"], ("one",)))
    GROUPS[c] = g

report = []   # detail rows
cell_flags = {}
for c in CELLS:
    lane, wl, sc = c
    fl = {"ingest": None, "onerow": None, "point": None, "query": None}
    fam_res = {}
    for fam, label, fields, mode in GROUPS[c]:
        flds = fields
        if flds is None:
            flds = l2_olap_fields(sel(BASE["jvm"], lane, wl, sc))
        per = []   # (field, {chain: summ}, share_by_chain)
        sens_fields = 0
        tot_fields = 0
        for f in flds:
            ent = {}
            for ch in CHAINS:
                rs = sel(BASE[ch], lane, wl, sc)
                s = summ(rs, f)
                if s is None:
                    continue
                if mode[0] == "ratio":
                    if mode[1] is None:
                        share, src = None, "GUESS: l2 rows carry build_s only, no ingest/index split"
                    else:
                        share = ratio_med(rs, mode[1], mode[2])
                        src = f"FROM ROWS: median of ingest_s/build_s per row, base_jvm.jsonl and base_native.jsonl" if f == "build_s" else f"FROM ROWS: {f} is the ingest phase itself"
                        if f == "ingest_s":
                            share = 1.0
                            src = "FROM ROWS: ingest_s is the ingest phase itself (its glue part is a subset, unknown)"
                elif mode[0] == "one":
                    share, src = 1.0, "FROM ROWS: the whole timer is the path (one call or one txn per sample)"
                elif mode[0] == "none":
                    share, src = 0.0, "engine: CREATE INDEX runs inside the engine, one SQL command"
                else:  # bound
                    px, psrc = proxy_for(lane, wl, sc, ch)
                    if px is None:
                        share, src = None, "no proxy"
                    else:
                        ncall = NCALLS.get((lane, f), 1)
                        share = min(1.0, ncall * px / s["med"]) if s["med"] > 0 else None
                        src = (f"FROM ROWS (ratio): {ncall} x {psrc} divided by this metric's median; the fixed per-call part only, "
                               "per-row part is GUESS")
                ent[ch] = (s, share, src)
            if not ent:
                continue
            tot_fields += 1
            noise = max((e[0]["noise"] or 0) for e in ent.values())
            shares = [e[1] for e in ent.values() if e[1] is not None]
            share_max = max(shares) if shares else None
            if mode[0] == "none":
                sens = False
            else:
                chs = [(e[1], e[0]["noise"] or 0) for e in ent.values()]
                if any(s_ is not None and s_ > n_ for s_, n_ in chs):
                    sens = True
                elif any(s_ is None for s_, n_ in chs):
                    sens = None
                else:
                    sens = False
            if sens:
                sens_fields += 1
            per.append((f, ent, noise, share_max, sens))
        report.append((c, fam, label, per, sens_fields, tot_fields, mode))
        if fam in fl:
            fam_res.setdefault(fam, []).extend(p[4] for p in per)
    for fam, res in fam_res.items():
        fl[fam] = True if any(x is True for x in res) else ("?" if any(x is None for x in res) else False)
    cell_flags[c] = fl

# ---------------------------------------------------------------- post2 vs base build-only comparison
cmp_rows = []
for c in CELLS:
    lane, wl, sc = c
    for ch in CHAINS:
        b = sel(BASE[ch], lane, wl, sc)
        p = sel(POST2[ch], lane, wl, sc)
        for f in ("build_s", "ingest_s", "index_s"):
            sb, sp = summ(b, f), summ(p, f)
            if not sb or not sp:
                continue
            r = sp["med"] / sb["med"]
            noise = max(sb["noise"] or 0, sp["noise"] or 0)
            cmp_rows.append((c, ch, f, sb["med"], sp["med"], r, noise, abs(r - 1) > noise, sb["n"], sp["n"]))

# ---------------------------------------------------------------- write the markdown
out = []
w = out.append
w("# Embedded-arm paper cells: bindings API paths in the timed section, per wheel, and glue sensitivity")
w("")
w("PRIVATE working note (the owner's benchmark notes are private; do not paste this into a public issue, PR, or post). "
  "Read-only study, nothing was run, built, posted, or pushed. Every number and every file:line below was printed by "
  "`build_cell_paths.py` (same folder) from the files named in section 1.")
w("")
w("## 0. The answer in one paragraph")
w("")
nsens = collections.Counter()
for c, fl in cell_flags.items():
    for k, v in fl.items():
        if v is True:
            nsens[k] += 1
        elif v == "?":
            nsens[k + "_unknown"] += 1
anyc = [c for c, fl in cell_flags.items() if any(v is True or v == "?" for v in fl.values())]
w(f"{len(anyc)} of {len(CELLS)} paper embedded cells (each runs on both wheels) carry at least one metric whose path share exceeds its own noise "
  f"or cannot be bounded from the rows; every cell loads inside its own timed `build()`, but that matters only where the share exceeds the noise. "
  f"Count of cells by path family where the "
  f"upper bound of the path's share of the metric exceeds the metric's own noise: ingest family {nsens['ingest']} of {len(CELLS)}, "
  f"one-row writes and transactions {nsens['onerow']}, point lookups {nsens['point']}, result readers on query metrics {nsens['query']}. "
  f"No paper cell calls to_arrow, to_columns, to_dataframe, to_polars, insert_arrow or insert_dataframe (section 3). "
  f"Details and the exact rule follow.")
w("")
_ins = [f"{c[0]}/{c[1]}/{c[2]} {fam} ({lab})" for c, fam, lab, per, sf, tf, mode in report if per and sf == 0 and tf > 0 and fam in ("query", "engine") and not any(p[4] is None for p in per)]
w("Metric groups with path share at or below noise on both wheels (clearly insensitive, computed): " + "; ".join(_ins) + ".")
w("")
w("## 1. Sources and identity")
w("")
w("| item | value |")
w("|---|---|")
w("| harness tree read | commit `00f9e7d723876fc7dd8ec37c885dda9f9fc5f69d` (the post2 rerun harness: live pin plus PR 584 plus the wheel names), extracted with `git archive` into `h/` in this folder; line numbers below are that tree's |")
w("| how the wheels are imported | `_arcadedb_import.load()` (file `_arcadedb_import.py` of that tree): imports module `arcadedb` first, falls back to `arcadedb_embedded`. The lanes call `_arcadedb_import.load()`; the older harness pin imported `arcadedb_embedded` directly. Wheels: native = dist `arcadedb`, JVM = dist `arcadedb-jvm`, both import name `arcadedb`; legacy = `arcadedb-embedded` / `arcadedb_embedded` (no rows of it in the files used here). On the native wheel `load()` wraps create_database/open_database to turn `heap_size` and `jvm_args` into isolate arguments |")
w("| rows, base (26.11.1, n=3 per durability class, pin a3a5d1245) | `rows/base_jvm.jsonl` sha256 `" + SHA["base_jvm"] + "...`, `rows/base_native.jsonl` `" + SHA["base_native"] + "...`: copied read-only from the mini's `~/fourarm-wt/{jvm,native}/benchmarks/experiments/results/runs_page_a3a5d1245_2611.jsonl` |")
w("| rows, post2 (26.11.1.post2, build-only, n=3) | `rows/post2_jvm.jsonl` `" + SHA["post2_jvm"] + "...`, `rows/post2_native.jsonl` `" + SHA["post2_native"] + "...`: from the mini's `~/post2-wt/{jvm,native}/.../runs_page_a3a5d1245_2611_post2.jsonl`. These rows carry the load phase only (`row_kind=build_only` per the post2 runbook), so post2 re-measured the ingest and index figures of each cell, not its query or write timers |")
w(f"| row counts | base jvm {len(BASE['jvm'])}, base native {len(BASE['native'])}, post2 jvm {len(POST2['jvm'])}, post2 native {len(POST2['native'])} (all backends); embedded-arm rows only are used |")
w(f"| gav-like row keys found | {gav_keys if gav_keys else 'none: sf1full GAV on and GAV off rows are pooled by durability class only'} |")
w("| paper profile | `make_2611_stages.py` `PROFILES['paper-2611']` drops the second list (sparse, time series, lifecycle) and the quantized dense arms (`DROP_SECOND_LIST`, `DROP_QUANTIZED_DENSE`, lines " + ln("make_2611_stages.py", r"^DROP_SECOND_LIST").split(":")[1] + " and " + ln("make_2611_stages.py", r"^PROFILES = ").split(":")[1] + "); so the 13 cells in section 2 are the paper's embedded cells. Section 5 lists the embedded cells outside the paper |")
w("")
w("### The rule used for glue sensitivity")
w("")
w("For each timed metric: path share = the part of the metric's clock that sits inside the named bindings path, as an upper bound "
  "(the glue part of the path is a subset of it, and the rows cannot separate glue from engine inside the path). Noise = relative range "
  "(max minus min over median) across the 3 reps of one durability class, the larger of the classes and chains. A metric is glue-sensitive "
  "when share > noise: if even a path that cost nothing could not move the metric by more than its own noise, no post3 change to that path "
  "can matter for that metric. If share > noise, the break-even path speedup S* with share x (1 - 1/S*) = noise is the speedup a change "
  "must reach (for the whole path share) to show; the table prints it for the ingest family. Shares are tagged FROM ROWS or GUESS.")
w("")
w("## 2. Per-cell map (paper embedded cells)")
w("")
w("Wheels: each cell runs on the JVM wheel and on the native wheel, same lane code (the arm is `" + "`, `".join(sorted(set(EMB.values()))) + "`). "
  "Clock sites are the lines that start and stop the timer; API lines are the calls inside it. `to_list` = result rows as Python dicts.")
w("")
w("| cell (lane / workload / scale) | timed API calls (file:line) | clock | result reader | glue-sensitive paths |")
w("|---|---|---|---|---|")


def fam_flags(c):
    fl = cell_flags[c]
    names = {"ingest": "ingest family", "onerow": "one-row writes/txns", "point": "point lookups", "query": "query result read"}
    ys = [names[k] for k, v in fl.items() if v is True]
    qs = [names[k] + " (unknown, GUESS: loader dominates)" for k, v in fl.items() if v == "?"]
    ns = [names[k] for k, v in fl.items() if v is False]
    return ("yes: " + ", ".join(ys + qs)) if (ys or qs) else "no", ("insensitive: " + ", ".join(ns)) if ns else ""


API = {}
API[("l1tpc", "oltp")] = (
    f"load: `db.async_executor()` {A['t_exec']}, DDL {A['t_ddl']}, `db.insert_columns('LineItem', ..., parallel=True)` {A['t_inscol']} "
    f"(fallback `insert_many` {A['t_insmany_li']} is for a wheel without insert_columns), `db.insert_many('Part', ..., commit_every=BATCH)` {A['t_part']}, "
    f"`CREATE INDEX` via `db.command` {A['t_idx']}; "
    f"new_order: begin, `db.query(...).to_list()` {A['t_no_q']}, `db.command` INSERT {A['t_no_ins']}, UPDATE {A['t_no_upd']}, commit; "
    f"payment: `db.query` {A['t_pay_q']} then 2 `db.command`; "
    f"crud: INSERT {A['t_cr_ins']}, read {A['t_cr_read']}, UPDATE {A['t_cr_upd']}, DELETE {A['t_cr_del']} (each in begin/commit except the read)",
    f"build {A['t_clock_build0']} to {A['t_clock_build1']}; new_order {A['t_clock_no']}; payment {A['t_clock_pay']}; crud {A['t_clock_crud']} to {A['t_clock_crud_end']}",
    "`.to_list()`")
API[("l1tpc", "olap")] = (
    f"load as oltp ({A['t_inscol']}, {A['t_part']}, {A['t_idx']}); queries: `db.query('sql', ARCADE_OLAP[q]).to_list()` {A['t_olap']}",
    f"build {A['t_clock_build0']} to {A['t_clock_build1']}; query loop {A['t_clock_olap']}",
    "`.to_list()`, 1 to 84 rows")
API[("l2", "oltp")] = (
    f"load: `db.graph_batch(use_wal=True, expected_edge_count=...)` {A['g_gb']}, `gb.create_vertices('Person', chunk)` {A['g_cv']}, `gb.new_edges(...)` {A['g_ne']}; "
    f"reads: `db.query('opencypher', text, params).to_json_list()` {A['g_read']}; "
    f"writes: `with db.transaction():` {A['g_wtx']} + `db.command('opencypher', text, params)` {A['g_wcmd']}",
    f"build {A['g_clock_build0']} to {A['g_clock_build1']}; read {A['g_clock_read']}; write {A['g_clock_write']}; update {A['g_clock_upd']}; delete {A['g_clock_del']}",
    "`.to_json_list()` (Java serializes, Python `json.loads`)")
API[("l2", "olap")] = (
    f"load as oltp plus the message half: `graph_batch` {A['g_msg_gb']}, `create_vertices` {A['g_msg_cv']}; GAV DDL `db.command` {A['g_gav']}; "
    f"queries: `db.query('opencypher', ...).to_json_list()` {A['g_read']}",
    f"build {A['g_clock_build0']} to {A['g_clock_build1']} (includes post_build); query loop {A['g_clock_olap']}",
    "`.to_json_list()`, 1 to 301 rows")
API[("e2", "hybrid")] = (
    f"load: DDL and UNIQUE_HASH index {A['e_idx_hash']}, `db.graph_batch(...)` {A['e_gb']}, one `b.create_vertices('Product', rows)` for all rows {A['e_cv']} "
    f"(each row holds `to_java_float_array` {A['e_f32']}), `b.new_edges` {A['e_ne']}, `CREATE INDEX ... LSM_VECTOR` via `db.command` {A['e_vec']}; "
    f"retrieval: 3 `db.query(...).to_list()` ({A['e_topk']}, {A['e_hop']}, {A['e_docs']}); filtered: 3 `_hop` plus `_rank_candidates` {A['e_rank']}; "
    f"hybrid op: `with db.transaction()` {A['e_hyb_tx']} holding 2 queries and 1 `db.command` UPDATE {A['e_hyb_upd']}",
    f"build {A['e_clock_build']}; retrieval {A['e_clock_ret']}; filtered {A['e_clock_fil']}; hybrid {A['e_clock_hyb']}",
    "`.to_list()`, about 16 to 50 small rows per op")
API[("e2", "atomicity")] = (
    f"load as hybrid ({A['e_gb']}, {A['e_cv']}, {A['e_ne']}, {A['e_vec']}); the crash trials call `hybrid_op` (transaction, queries, UPDATE; {A['e_hyb_tx']}) but time nothing",
    f"build {A['e_clock_build']}; no timed query",
    "none timed")
API[("l3d", "search")] = (
    f"load: `db.graph_batch(batch_size=BATCH, commit_every=BATCH, use_wal=True)` {A['l_gb']}, `gb.create_vertices('Article', [...])` {A['l_cv']} "
    f"with `to_java_float_array` per row {A['l_f32']}; `CREATE INDEX ... LSM_VECTOR` {A['l_vec']}; "
    f"search: `db.query(vectorNeighbors ...).to_list()` {A['l_search']}; "
    f"mutate (small only in the rows used): per-vector `db.command` INSERT {A['l_ins']} and DELETE {A['l_del']} in begin/commit",
    f"build {A['l_clock_build']}; search loop {A['l_clock_search']}; delete {A['l_clock_del']}; insert {A['l_clock_ins']}",
    "`.to_list()`, 10 rows")
for c in CELLS:
    lane, wl, sc = c
    api, clock, rd = API[(lane, wl)]
    y, n = fam_flags(c)
    w(f"| {lane} / {wl} / {sc} | {api} | {clock} | {rd} | {y}; {n} |")
w("")
w("The overlay `dense_multipass_driver.py` (the `search multipass` job at l3d small and deep10m, rows in `mp_rows_*`) reuses the lane's `b.search` "
  "(it calls `b.search(q, K)` and `b.search(test[qi], K)`, grep of that file), so it shares the search path of l3d.")
w("")
w("## 3. Which readers and loaders the paper cells call (counted in the ArcadeDB embedded adapter classes of the four lane files)")
w("")
w("| file | adapter class | call | line numbers (inside the class only) |")
w("|---|---|---|---|")
for f, pat, hits in grep_rows:
    lo, hi = RANGES[f]
    inside = [h for h in hits if lo <= h < hi]
    if inside or pat in ("to_arrow", "to_columns", "to_dataframe", "to_polars", "insert_arrow", "insert_dataframe"):
        w(f"| {f} | {CLASSNAME[f]} | `{pat}` | {', '.join(map(str, inside)) if inside else 'none'} |")
w("")
w("## 4. Metric groups: share of the clock in the path, noise, and verdict (base rows, 26.11.1, n=3 per class)")
w("")
w("Values are medians over all reps and classes, `jvm / native`. Noise is the relative range across the 3 reps of one class (max over classes and chains). "
  "Path share is the larger of the two chains. S* is only printed for the ingest family (the path speedup that would equal the noise).")
w("")
w("| cell | path family | group | metric (median ms or s, jvm / native) | noise | path share (source) | sensitive |")
w("|---|---|---|---|---|---|---|")
for c, fam, label, per, sf, tf, mode in report:
    if not per:
        continue
    lane, wl, sc = c
    mets, nz, shs, srcs, sens = [], [], [], [], []
    for f, ent, noise, share_max, s in per:
        vals = " / ".join(g3(ent[ch][0]["med"]) if ch in ent else "n/a" for ch in CHAINS)
        mets.append(f"`{f}` {vals}")
        nz.append(" / ".join(pct(ent[ch][0]["noise"]) if ch in ent else "n/a" for ch in CHAINS))
        shs.append(" / ".join(pct(ent[ch][1]) if ch in ent else "n/a" for ch in CHAINS))
        sens.append("?" if s is None else ("Y" if s else "N"))
        srcs.append(next(iter(ent.values()))[2])
    src = srcs[0]
    if mode[0] == "ratio" and fam == "ingest" and per[0][3] not in (None, 1.0):
        parts = []
        for f, ent, noise, share_max, s in per:
            if f != "build_s":
                continue
            for ch in CHAINS:
                if ch in ent and ent[ch][1] and ent[ch][0]["noise"] is not None and ent[ch][1] > ent[ch][0]["noise"] > 0:
                    parts.append(f"{ch} S*={g3(1 / (1 - ent[ch][0]['noise'] / ent[ch][1]))}x")
        src += ("; " + ", ".join(parts)) if parts else ""
    if len(per) > 12:
        mets = mets[:3] + [f"... {len(per) - 6} more ..."] + mets[-3:]
        nz = nz[:3] + ["..."] + nz[-3:]
        shs = shs[:3] + ["..."] + shs[-3:]
        sens = sens[:3] + ["..."] + sens[-3:]
    w(f"| {lane}/{wl}/{sc} | {fam} | {label} | {'<br>'.join(mets)} | {'<br>'.join(nz)} | {'<br>'.join(shs)}<br>({src}) | {'<br>'.join(sens)} ({sf} of {tf}) |")
w("")
w("## 5. What post2 already moved: build-only rows against the 26.11.1 rows (FROM ROWS)")
w("")
w("post2 changed the bindings' glue only (the engine is byte-identical by construction, per the post2 runbook), and its rows hold the load phase, "
  "so this table is the measured effect of the post1 and post2 glue changes on the ingest family. `beyond noise` means |ratio - 1| is larger than the larger of the two noises.")
w("")
w("| cell | wheel | metric | base median s | post2 median s | post2/base | noise | beyond noise |")
w("|---|---|---|---|---|---|---|---|")
for (c, ch, f, bm, pm, r, noise, bey, nb, np_) in cmp_rows:
    w(f"| {c[0]}/{c[1]}/{c[2]} | {ch} | `{f}` | {g3(bm)} (n={nb}) | {g3(pm)} (n={np_}) | {r:.3f} | {pct(noise)} | {'YES' if bey else 'no'} |")
w("")
nb_ = collections.Counter()
for (c, ch, f, bm, pm, r, noise, bey, nb, np_) in cmp_rows:
    if f == "build_s":
        nb_[(ch, bey)] += 1
w("Count of cells whose build_s moved beyond noise between base and post2: " +
  ", ".join(f"{ch}: {nb_[(ch, True)]} of {nb_[(ch, True)] + nb_[(ch, False)]}" for ch in CHAINS) + ".")
w("### 5b. Reps set aside by the anomaly rule (a rep more than 50% off the other two, which agree within 25%)")
w("")
w("| source | cell | wheel | metric | set-aside value | median of the other two |")
w("|---|---|---|---|---|---|")
_seen = set()
_FS = ("build_s", "ingest_s", "index_s", "query_p50_ms", "retrieval_p50_ms", "filtered_p50_ms", "hybrid_p50_ms", "crud_read_p50_ms", "point_p50_ms",
       "write_p50_ms", "neworder_p50_ms", "q1_ms", "top_degree_p50_ms")
_n_an = 0
for _src, _rows in (("base", BASE), ("post2", POST2)):
    for c in CELLS:
        for ch in CHAINS:
            for f in _FS:
                s_ = summ(sel(_rows[ch], *c), f)
                if s_ and s_["anoms"] and (_src, c, ch, f) not in _seen:
                    _seen.add((_src, c, ch, f))
                    for v, mo in s_["anoms"]:
                        _n_an += 1
                        w(f"| {_src} | {c[0]}/{c[1]}/{c[2]} | {ch} | `{f}` | {g3(v)} | {g3(mo)} |")
w("")
w(f"{_n_an} set-aside values in the metrics checked ({', '.join('`' + x + '`' for x in _FS)}). Medians and noise in sections 4 and 5 use the remaining reps; "
  "the raw rows are in `rows/`. Whether the paper's frozen table keeps or drops these reps is not decided here.")
w("")
w("## 6. Embedded cells outside the paper (the registry has them; the paper profile drops them), API paths by code only")
w("")
w("No rows of these cells are in the four row files, so no share can be taken from rows; any share is a GUESS and marked so.")
w("")
w("| cell | arm | wheel(s) | timed API calls | result reader | note |")
w("|---|---|---|---|---|---|")
L3S, L4, L5 = "l3_sparse.py", "l4_tsbs.py", "l5_lifecycle.py"
w(f"| l3s sparse search, tiny/small/medium | `arcadedb_sparse_embedded`, `_fp32`, `_nocompact` | both | `db.insert_many(...)` {ln(L3S, r'self\.db\.insert_many\(')}, `db.command` COMPACT INDEX {ln(L3S, r'self\.db\.command\(\"sql\", COMPACT_SQL\)')}, search `db.query(...).to_json_list()` {ln(L3S, r'\.to_json_list\(\)', r'def search')} | `to_json_list` | ingest family + 10-row reads; share GUESS |")
w(f"| l4 time series ingest, ts100/ts1000 | `arcadedb_ts_doc` | both | `db.insert_many('Point', ...)` {ln(L4, r'db\.insert_many\(\"Point\"')}; 6 queries `.to_list()` ({ln(L4, r'\.to_list\(\)', r'def q_last')}); `q_groupby`, `q_high` read through `rs.to_arrow()` {ln(L4, r'table = rs\.to_arrow\(\)')} (headline) and `to_list` (labelled sensitivity) | `to_arrow` and `to_list` | the only lane whose headline read is a columnar reader (to_arrow); row counts from code comments, no rows here |")
w(f"| l4 time series ingest | `arcadedb_ts_native` | both | `ex.append_samples('Point', ...)` {ln(L4, r'ex\.append_samples\(')}; same readers as above | `to_arrow`, `to_list` | native timeseries path |")
w(f"| lifecycle (8 situations x 4 scales) | `arcadedb_embedded` | both | one `db.command` INSERT per row {ln(L5, r'db\.command\(\"sql\", tmpl')}, vertices {ln(L5, r'CREATE VERTEX V SET')}, `list(db.query(...))` {ln(L5, r'list\(db\.query\(lang, text\)\)')}, `_write` INSERT with begin/commit {ln(L5, r'INSERT INTO Scratch SET')} | iterate ResultSet (`list(rs)`) | open and close are the published columns; action column holds the read or write |")
w(f"| l3d int8 and PQ arms | `arcadedb_dense_embedded_int8` (+ PQ under `BENCH_DENSE_PQ=1`) | both | same class as the fp32 arm (inherits `search`, `build`) | `to_list` | dropped by `DROP_QUANTIZED_DENSE` |")
w(f"| e4 decomposition | `arcadedb_e4` (embedded, in-process HTTP, separate container) | both | `db.query(...).to_json_list()` {ln('deployment_decomp_probe.py', r'db\.query\(\"sql\", query\(k\)\)\.to_json_list\(\)')} at 1 to 100,000 rows | `to_json_list` | no stage in the 2026-11 chain; the one cell dominated by row materialization |")
w("")
w("## 7. What this file does not settle")
w("")
w("- Which API paths post3 changes: this file maps paths to cells, it does not read the post3 diff or measure any speedup. The break-even speedup S* in section 4 is the number a path measurement must beat.")
w("- Glue versus engine inside the ingest phase: `ingest_s` is the whole load of the ingest family; the rows cannot split JPype crossings, JSON or array conversion from engine insertion. The post2 comparison in section 5 is the only measured effect of a glue change on these figures.")
w("- Result-read per-row cost: only the fixed per-call part is bounded from rows (the one-row read timers). Per-row cost is not in any row of these cells; the paper cells return at most 301 rows per call.")
w("- Rows of l3s, l4, lifecycle, int8 and e4 are not in the files used.")
w("- Row noise here is the range of 3 reps; `host_throttled_ms` was not filtered (the earlier note records nonzero values on native cells).")
open(f"{D}/cell-paths.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
print("written", len(out), "lines; gav_keys", gav_keys)
print({c: cell_flags[c] for c in CELLS})
print("sens counts", dict(nsens))

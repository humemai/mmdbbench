#!/usr/bin/env python3
"""minimize.py CLASSFILE DATA.json OUTDIR SHARD/NSHARDS [PER_GROUP]   (run with: uv run --no-project --with duckdb python -I minimize.py ...)
Takes CANDIDATE and INDEX-SELF rows of CLASSFILE (sample PER_GROUP per (class, template), shortest query first), shrinks data rows with ddmin and the
query (WHERE predicate parts, ORDER BY/LIMIT, select items), re-checks with all five engines, writes OUTDIR/<class>_<id>.json (repro: data, queries, answers of 2 ArcadeDB runs per variant, DuckDB, SQLite)."""
import json, os, re, subprocess, sys, collections, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare import classify
import run_oracles as RO
F = os.path.dirname(os.path.abspath(__file__))
FAST = True      # while shrinking only the typed variant is run (INDEX-SELF rows would need FAST = False)
TAGS = [("not-like", r"NOT LIKE|NOT \(s LIKE"), ("not-in-subquery", r"NOT IN \(SELECT"), ("in-subquery", r" IN \(SELECT"), ("utf16", r"s\.(length|substring|left|indexOf)\("), ("str-fn", r"s\.(toUpperCase|toLowerCase|trim|replace)\(")]
class Arc:
    def __init__(self, k):
        env = dict(os.environ, ARC_I="-i", QTMO="20")
        self.p = subprocess.Popen(["taskset", "-c", "12-15", f"{F}/arc.sh", "serve", f"/s/work/db-min{k}"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env, bufsize=1)
    def run(self, data, queries, raw=False, fast=False):
        self.p.stdin.write(json.dumps({"variants": ["typed"] if fast else ["typed", "idx", "idxpost", "bk4", "bk4idx", "idxchurn", "schemaless"], "data": data, "queries": queries, "raw": raw}, ensure_ascii=False) + "\n"); self.p.stdin.flush()
        while True:
            l = self.p.stdout.readline()
            if not l: raise RuntimeError("serve died")
            if l.startswith('{"') and '"multi"' in l: break
        m = json.loads(l)["multi"]
        if fast: m = {k: m["typed"] for k in ("typed", "idx", "idxpost", "bk4", "bk4idx", "idxchurn", "schemaless")}
        return {"arct": m.get("typed"), "arci": m.get("idx"), "arcp": m.get("idxpost"), "arcb": m.get("bk4"), "arcx": m.get("bk4idx"), "arcc": m.get("idxchurn"), "arcs": m.get("schemaless")}
    def close(self):
        try: self.p.stdin.close(); self.p.wait(timeout=10)
        except Exception: self.p.kill()
def answers(arc, data, qa, qs, raw=False, fast=False):
    r = arc.run(data, [qa], raw, fast)
    out = {e: (v[0] if v else {"ok": False, "err": "setup failed"}) for e, v in r.items()}
    out["duck"] = RO.run(RO.build_duck(data), qs, "duck"); out["lite"] = RO.run(RO.build_lite(data), qs, "lite")
    return out
def cls_of(arc, data, qa, qs, ordered):
    rec = answers(arc, data, qa, qs, fast=FAST); c, sub, _ = classify(rec, ordered); return c, sub
# ---------- query reduction
def scan(t, start, stops):
    """first index >= start at paren depth 0 (relative) and outside quotes where one of `stops` starts, or a closing paren that would go below 0; None -> end"""
    d = 0; q = False; i = start
    while i < len(t):
        c = t[i]
        if q:
            if c == "\\": i += 2; continue
            if c == "'": q = False
        elif c == "'": q = True
        elif c == "(": d += 1
        elif c == ")":
            if d == 0: return i
            d -= 1
        elif d == 0 and any(t.startswith(s, i) for s in stops): return i
        i += 1
    return len(t)
def split_top(t, ops=(" AND ", " OR ")):
    """split t at depth 0 on AND/OR (not the AND of BETWEEN); returns (parts, op) or None if mixed/none"""
    d = 0; q = False; i = 0; last = 0; parts = []; between = False; op = None
    while i < len(t):
        c = t[i]
        if q:
            if c == "\\": i += 2; continue
            if c == "'": q = False
        elif c == "'": q = True
        elif c == "(": d += 1
        elif c == ")": d -= 1
        elif d == 0:
            if t.startswith(" BETWEEN ", i): between = True
            for o in ops:
                if t.startswith(o, i):
                    if o == " AND " and between: between = False; break
                    if op not in (None, o): return None
                    op = o; parts.append(t[last:i]); last = i + len(o); i += len(o) - 1; break
        i += 1
    if op is None: return None
    parts.append(t[last:]); return parts, op
def strip_par(t):
    while t.startswith("(") and t.endswith(")") and scan(t[1:], 0, ()) == len(t) - 2: t = t[1:-1]
    return t
def descendants(p):
    """all sub-predicates of p, breadth-first (smaller last is not needed: tried in order of generation)"""
    p = strip_par(p); out = []
    sp = split_top(p)
    if sp: out += [strip_par(x) for x in sp[0]]
    elif p.startswith("NOT (") and p.endswith(")") and scan(p[5:], 0, ()) == len(p) - 6: out.append(strip_par(p[5:-1]))
    res = []
    for o in out: res.append(o)
    for o in out: res += descendants(o)
    return res
STOPS = (" GROUP BY ", " ORDER BY ", " LIMIT ", " SKIP ", " OFFSET ")
def where_span(t):
    i = t.find(" WHERE ")
    if i < 0: return None
    s = i + 7; e = scan(t, s, STOPS); return s, e
def query_variants(qa, qs):
    """yield (qa2, qs2) simplifications, most aggressive first"""
    wa, ws = where_span(qa), where_span(qs)
    if wa and ws:
        ta, ts = qa[wa[0]:wa[1]], qs[ws[0]:ws[1]]
        # no WHERE at all
        yield qa[:wa[0] - 7] + qa[wa[1]:], qs[:ws[0] - 7] + qs[ws[1]:]
        da, ds = descendants(ta), descendants(ts)
        if len(da) == len(ds):
            for x, y in sorted(zip(da, ds), key=lambda z: len(z[0])): yield qa[:wa[0]] + x + qa[wa[1]:], qs[:ws[0]] + y + qs[ws[1]:]
    if " ORDER BY " in qa and " ORDER BY " in qs:
        ia, is_ = qa.index(" ORDER BY "), qs.index(" ORDER BY ")
        ea, es = scan(qa, ia + 10, (" SKIP ", " LIMIT ")), scan(qs, is_ + 10, (" LIMIT ", " OFFSET "))
        yield qa[:ia] + qa[ea:], qs[:is_] + qs[es:]
    m1, m2 = re.search(r" SKIP \d+", qa), re.search(r" OFFSET \d+", qs)
    if m1 and m2: yield qa[:m1.start()] + qa[m1.end():], qs[:m2.start()] + qs[m2.end():]
    # select items
    if qa.startswith("SELECT ") and qs.startswith("SELECT "):
        ea, es = scan(qa, 7, (" FROM ",)), scan(qs, 7, (" FROM ",))
        ia, is_ = qa[7:ea], qs[7:es]
        pa, ps = split_comma(ia), split_comma(is_)
        if len(pa) == len(ps) and len(pa) > 1:
            for k in range(len(pa)):
                yield "SELECT " + ", ".join(pa[:k] + pa[k + 1:]) + qa[ea:], "SELECT " + ", ".join(ps[:k] + ps[k + 1:]) + qs[es:]
def split_comma(t):
    d = 0; q = False; parts = []; last = 0; i = 0
    while i < len(t):
        c = t[i]
        if q:
            if c == "\\": i += 2; continue
            if c == "'": q = False
        elif c == "'": q = True
        elif c in "([": d += 1
        elif c in ")]": d -= 1
        elif c == "," and d == 0: parts.append(t[last:i].strip()); last = i + 1
        i += 1
    parts.append(t[last:].strip()); return parts
# ---------- data reduction
def ddmin(rows, fails):
    n = 2
    while len(rows) >= 2:
        sz = max(1, len(rows) // n); chunks = [rows[i:i + sz] for i in range(0, len(rows), sz)]; red = False
        for c in chunks:                                  # try a chunk alone
            if len(c) < len(rows) and fails(c): rows, n, red = c, 2, True; break
        if not red:
            for k in range(len(chunks)):                  # try the complement
                comp = [r for j, c in enumerate(chunks) if j != k for r in c]
                if len(comp) < len(rows) and fails(comp): rows, n, red = comp, max(n - 1, 2), True; break
        if not red:
            if sz == 1: break
            n = min(len(rows), n * 2)
    return rows
def mask(q):
    q = re.sub(r"'(?:[^'\\]|\\.)*'", "S", q); q = re.sub(r"-?\d+(\.\d+)?([eE][-+]?\d+)?", "N", q); return re.sub(r"\s+", " ", q)
def minimize(arc, data, rec):
    qa, qs, ordered = rec["q"], rec["s"], rec["ordered"]; target = rec["class"]
    ok = lambda d, a, s, o: cls_of(arc, d, a, s, o)[0] == target
    if not ok(data, qa, qs, ordered): return None
    T, U = data["T"], data["U"]
    for rnd in range(2):
        T = ddmin(T, lambda c: ok({"T": c, "U": U}, qa, qs, ordered))
        if "FROM U" in qa or "FROM U" in qs: U = ddmin(U, lambda c: ok({"T": T, "U": c}, qa, qs, ordered))
        else: U = []
        d = {"T": T, "U": U}; changed = True
        while changed:
            changed = False
            for a2, s2 in query_variants(qa, qs):
                o2 = ordered and " ORDER BY " in a2
                if (a2, s2) != (qa, qs) and ok(d, a2, s2, o2): qa, qs, ordered, changed = a2, s2, o2, True; break
    return {"T": T, "U": U}, qa, qs, ordered
def main():
    cf, df, od, shard = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]; per = int(sys.argv[5]) if len(sys.argv) > 5 else 8
    k, n = map(int, shard.split("/")); os.makedirs(od, exist_ok=True)
    data = json.load(open(df, encoding="utf-8"))
    recs = [json.loads(l) for l in open(cf, encoding="utf-8")]
    by = collections.defaultdict(list)
    for r in recs:
        if r["class"] in ("CANDIDATE", "INDEX-SELF"): by[(r["class"], r["tmpl"])].append(r)
    todo = []; bt = collections.defaultdict(list)
    for key, rs in sorted(by.items()):
        for r in rs: bt[(key[0], next((n for n, rx in TAGS if re.search(rx, r["q"])), "other"))].append(r)
    for key, rs in sorted(bt.items()):
        rs.sort(key=lambda r: len(r["q"])); per_t = collections.defaultdict(list)
        for r in rs: per_t[r["tmpl"]].append(r)
        pick = []
        while len(pick) < per and any(per_t.values()):
            for t in sorted(per_t):
                if per_t[t] and len(pick) < per: pick.append(per_t[t].pop(0))
        todo += pick
    todo = todo[k::n]; arc = Arc(k)
    for i, rec in enumerate(todo):
        out = f"{od}/{rec['class']}_{rec['id']}.json"
        if os.path.exists(out): continue
        try: res = minimize(arc, data, rec)
        except Exception as e: print("ERR", rec["id"], e, flush=True); arc.close(); arc = Arc(k); continue
        if res is None: print("NOREPRO", rec["id"], flush=True); continue
        d, qa, qs, ordered = res
        runs = [arc.run(d, [qa], True), arc.run(d, [qa], True)]
        ans = {"arc_typed": [r["arct"][0] for r in runs], "arc_idx": [r["arci"][0] for r in runs], "arc_idxpost": [r["arcp"][0] for r in runs], "arc_bk4": [r["arcb"][0] for r in runs], "arc_bk4idx": [r["arcx"][0] for r in runs], "arc_idxchurn": [r["arcc"][0] for r in runs], "arc_schemaless": [r["arcs"][0] for r in runs], "duckdb": RO.run(RO.build_duck(d), qs, "duck"), "sqlite": RO.run(RO.build_lite(d), qs, "lite")}
        rec2 = {"id": rec["id"], "tmpl": rec["tmpl"], "class": rec["class"], "arcadedb_sql": qa, "oracle_sql": qs, "ordered": ordered, "mask": mask(qa), "data": d, "answers": ans,
                "original_arcadedb_sql": rec["q"], "classify_after_min": list(cls_of(arc, d, qa, qs, ordered))}
        json.dump(rec2, open(out, "w", encoding="utf-8"), ensure_ascii=False)
        print("OK", rec["id"], rec["class"], len(d["T"]), len(d["U"]), qa[:140], flush=True)
    arc.close()
if __name__ == "__main__": main()

"""REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.
compare.py DIR [show ID] : DIR/{queries.jsonl,duck.jsonl,arc.jsonl} -> DIR/class.jsonl + counts.
Classes: AGREE | CANDIDATE (duck == document-type answer in every phase, a TIMESERIES answer (M or M1, any phase) differs) |
CHANGE (TIMESERIES answer differs between P1..P4, i.e. after reopen / compaction, and is not already a CANDIDATE) |
NOTE (document type differs from duck, so the oracles disagree) | ERR (TIMESERIES errors while duck and the document type answer) | UNSUP (all ArcadeDB relations error)."""
import sys, json, math, re, collections
D = sys.argv[1]
Q = {}; [Q.__setitem__(q["id"], q) for q in map(json.loads, open(f"{D}/queries.jsonl"))]
duck = {r["id"]: r for r in map(json.loads, open(f"{D}/duck.jsonl"))}
arc = collections.defaultdict(dict)
for r in map(json.loads, open(f"{D}/arc.jsonl")): arc[r["id"]][(r["rel"], r["ph"])] = r
def nv(x):
    if x == "NaN": return None
    if isinstance(x, bool): return int(x)
    if isinstance(x, float) and x.is_integer() and abs(x) < 2**53: return int(x)
    return x
def eq(a, b):
    a, b = nv(a), nv(b)
    if a is None or b is None: return a is None and b is None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int): return a == b
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    return a == b
def key(row): return tuple((0, "") if nv(c) is None else (1, "%.6g" % nv(c)) if isinstance(nv(c), (int, float)) else (2, str(c)) for c in row)
def roweq(a, b): return len(a) == len(b) and all(eq(x, y) for x, y in zip(a, b))
def rows_eq(A, B, ordered):
    if len(A) != len(B): return False
    if not ordered: A, B = sorted(A, key=key), sorted(B, key=key)
    return all(roweq(a, b) for a, b in zip(A, B))
def cands(q, row):  # derive: candidate sets per fn for one DuckDB row (key, k, a, z, fv, lv)
    _, k, a, z, fv, lv = row; out = []
    for fn in q["fns"]:
        if not k: out.append(None); continue
        if fn == "first": out.append(fv)
        elif fn == "last": out.append(lv)
        elif fn == "delta": out.append([0.0] if k == 1 else [l - f for l in lv for f in fv])
        else: out.append(None if (k < 2 or z == a) else [(l - f) / ((z - a) / 1000.0) for l in lv for f in fv])
    return out
def inset(v, c): return (c is None and nv(v) is None) or (c is not None and any(eq(v, x) for x in c))
def good(q, A, O):
    """A = ArcadeDB rows, O = DuckDB rows (list). True if equivalent."""
    k = q["kind"]
    if k == "multiset": return rows_eq(A, O, q.get("ordered", False))
    if k == "orderlimit":
        n = q["limit"]; exp = min(n, len(O))
        if len(A) != exp: return False
        if any(not eq(a[0], o[0]) for a, o in zip(A, O)): return False
        if not A: return True
        last = A[-1][0]; ai = [a for a in A if eq(a[0], last)]; oi = [o for o in O if eq(o[0], last)]
        if len(A) < n or len(O) == len(A): return rows_eq(A, O[:len(A)], False) if len(O) == len(A) else rows_eq(A, O, False)
        if not rows_eq([a for a in A if not eq(a[0], last)], [o for o in O if not eq(o[0], last)][:len(A) - len(ai)], False): return False
        ok = list(oi)
        for a in ai:
            for i, o in enumerate(ok):
                if roweq(a, o): del ok[i]; break
            else: return False
        return True
    if k == "derive":
        if len(A) != len(O): return False
        A2 = {str(a[0]): a for a in sorted(A, key=lambda r: str(r[0]))};
        for o in O:
            a = A2.get(str(o[0]))
            if a is None: return False
            cs = cands(q, o)
            if any(not inset(a[1 + i], c) for i, c in enumerate(cs)): return False
        return True
def diffcols(q, A, O):
    if q["kind"] != "multiset" or len(A) != len(O) or not A: return "rowcount" if len(A) != len(O) else "?"
    A, O = (A, O) if q.get("ordered") else (sorted(A, key=key), sorted(O, key=key))
    bad = set()
    for a, o in zip(A, O):
        for i, (x, y) in enumerate(zip(a, o)):
            if not eq(x, y): bad.add(i)
    return ",".join(map(str, sorted(bad))) or "?"
def items(sql):
    s = sql.split(" FROM ")[0][len("SELECT "):]; out = []; d = 0; cur = ""
    for ch in s:
        if ch in "([": d += 1
        if ch in ")]": d -= 1
        if ch == "," and d == 0: out.append(cur.strip()); cur = ""
        else: cur += ch
    out.append(cur.strip()); return [re.sub(r" AS c\d+$", "", i) for i in out]
if len(sys.argv) > 3 and sys.argv[2] == "show":
    q = Q[sys.argv[3]]; print(q["sql"], q["p"]); print("DUCK:", q["duck"]); print(json.dumps(duck[q["id"]])[:1500])
    for k, v in sorted(arc[q["id"]].items()): print(k, json.dumps(v)[:1500])
    sys.exit()
cnt = collections.Counter(); groups = collections.defaultdict(list)
with open(f"{D}/class.jsonl", "w") as o:
    for qid, q in Q.items():
        d = duck[qid]; a = arc[qid]
        def res(rel, ph):
            r = a.get((rel, ph)); return None if r is None or r["st"] != "ok" else r["rows"]
        if d["st"] != "ok": c = "DUCKERR"; det = d["err"][:100]
        elif all(a[(r, "P1")]["st"] != "ok" for r in ("M", "M1", "D") if (r, "P1") in a): c = "UNSUP"; det = a[("M", "P1")].get("err", "")[:120]
        else:
            O = d["rows"]
            docbad = [ph for ph in ("P1", "P2", "P3", "P4") if res("D", ph) is None or not good(q, res("D", ph), O)]
            tsbad = [f"{r}:{ph}" for r in ("M", "M1") for ph in ("P1", "P2", "P3", "P4") if (r, ph) in a and (res(r, ph) is None or not good(q, res(r, ph), O))]
            tserr = [x for x in tsbad if a[tuple(x.split(":"))]["st"] != "ok"]
            if q["kind"] == "orderlimit": changed = any([r[0] for r in res(rr, p)] != [r[0] for r in res(rr, "P1")] for rr in ("M", "M1") for p in ("P2", "P3", "P4") if res(rr, p) is not None and res(rr, "P1") is not None)
            else: changed = any(not good({**q, "kind": "multiset", "ordered": True} if q["kind"] == "multiset" and q.get("ordered") else {**q, "kind": "multiset"}, res(r, p), res(r, "P1")) for r in ("M", "M1") for p in ("P2", "P3", "P4") if res(r, p) is not None and res(r, "P1") is not None) if q["kind"] != "derive" else False
            det = ""
            if docbad: c = "NOTE"; det = "doc:" + ",".join(docbad)
            elif tsbad: c = "ERR" if len(tserr) == len(tsbad) else "CANDIDATE"; det = ",".join(tsbad)
            elif changed: c = "CHANGE"
            else: c = "AGREE"
            if c == "CANDIDATE":
                r0 = [x for x in tsbad if a[tuple(x.split(":"))]["st"] == "ok"][0].split(":"); A = res(*r0)
                dc = diffcols(q, A, O) if q["kind"] == "multiset" else q["kind"]
                it = items(q["sql"]); ex = "|".join(it[int(i)] if i.isdigit() and int(i) < len(it) else i for i in dc.split(","))
                det += " cols=" + dc; groups[(q["kind"], ex, len(set(x.split(":")[1] for x in tsbad)))].append(qid)
            if c == "ERR": groups[("ERR", a[tuple(tserr[0].split(":"))]["err"][:90], 0)].append(qid)
            if c == "CHANGE": groups[("CHANGE", q["sql"][:60], 0)].append(qid)
        cnt[c] += 1; o.write(json.dumps({"id": qid, "class": c, "detail": det, "kind": q["kind"], "sql": q["sql"]}) + "\n")
print(dict(cnt))
for g, ids in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:45]: print(len(ids), g, ids[:3])

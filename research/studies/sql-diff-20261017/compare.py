#!/usr/bin/env python3
"""compare.py QUERIES PREFIX [-v] -> PREFIX.class.jsonl + counts.  Reads PREFIX.{arct,arci,arcs,duck,lite}.jsonl
arct/arci/arcs = ArcadeDB typed / typed+indexes / schemaless; duck = DuckDB; lite = SQLite.
Classes (priority order): INDEX-SELF (arct != arci), CANDIDATE (duck == lite, an ArcadeDB variant differs or errors), NOTE (duck != lite, or oracles error), UNSUP (ArcadeDB parse/unknown function), AGREE, ERR (all error), SKIP."""
import json, math, re, sys, collections
ARCV = ["arct", "arci", "arcp", "arcb", "arcx", "arcc", "arcs"]
NAMES = {"arct": "typed", "arci": "idx", "arcp": "idxpost", "arcb": "bk4", "arcx": "bk4idx", "arcc": "idxchurn", "arcs": "schemaless"}
def jl(p):
    out = {}
    try:
        for l in open(p, encoding="utf-8"):
            if l.strip(): r = json.loads(l); out[r["id"]] = r
    except FileNotFoundError: pass
    return out
def cell(v):
    if v is None: return None
    if isinstance(v, bool): return ("n", int(v), True)
    if isinstance(v, (int, float)):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)): return ("f", repr(v))
        return ("n", v, isinstance(v, int))
    if isinstance(v, str):
        if v in ("#NaN", "#nan"): return ("f", "nan")
        if v.startswith("#") and v[1:] in ("Infinity", "-Infinity", "inf", "-inf"): return ("f", "inf" if "-" not in v else "-inf")
        return ("s", v)
    if isinstance(v, list): return ("l", tuple(cell(x) for x in v))
    return ("?", repr(v))
def nkey(v):
    if isinstance(v, int): return v
    if v.is_integer(): return int(v)
    return float("%.9g" % v) + 0.0
def skey(t): return tuple(("n", nkey(c[1])) if isinstance(c, tuple) and c and c[0] == "n" else c for c in t)
def ceq(a, b):
    if isinstance(a, tuple) and isinstance(b, tuple):
        if len(a) == 3 and len(b) == 3 and a[0] == "n" and b[0] == "n":
            if a[2] and b[2]: return a[1] == b[1]          # both integers: exact (a long above 2^53 must not collapse into its neighbour)
            return math.isclose(float(a[1]), float(b[1]), rel_tol=1e-9, abs_tol=1e-9)
        return len(a) == len(b) and all(ceq(x, y) for x, y in zip(a, b))
    return a == b
class Rows:
    def __init__(self, rs): self.rs = rs
    def __eq__(self, o): return len(self.rs) == len(o.rs) and all(ceq(x, y) for x, y in zip(self.rs, o.rs))
def canon(rows, ordered):
    cols = sorted({c for r in rows for c in r})
    rs = [tuple(cell(r.get(c)) for c in cols) for r in rows]
    return Rows(rs if ordered else sorted(rs, key=lambda t: repr(skey(t))))
UNSUP = re.compile(r"syntax error|Unknown function|Unknown method|mismatched input|no viable alternative|extraneous input|Method .* not found|not supported", re.I)
def classify(rec, ordered):
    """rec: engine -> result dict. returns (class, sub, detail)"""
    ok = {e: r["ok"] for e, r in rec.items()}
    t = rec["arct"]
    if any((not r["ok"]) and r["err"] == "TOOBIG" for r in rec.values()): return "SKIP", "toobig", {}
    if not t["ok"] and UNSUP.search(t["err"]) and (rec["duck"]["ok"] or rec["lite"]["ok"]): return "UNSUP", t["err"].split("\n")[0][:70], {}
    A = {e: canon(r["rows"], ordered) for e, r in rec.items() if r["ok"]}
    def same(x, y):  # both ok and equal, or both erroring
        if ok[x] != ok[y]: return False
        return (not ok[x]) or A[x] == A[y]
    arcs = ARCV
    diff = [e for e in ARCV if e not in ("arct", "arcs") and not same("arct", e)]
    if diff:
        e0 = diff[0]; what = "err-vs-ok" if ok["arct"] != ok[e0] else "rows"
        orc = ok["duck"] and ok["lite"] and A["duck"] == A["lite"]
        o = "variant==oracle" if (orc and ok[e0] and A[e0] == A["duck"]) else ("typed==oracle" if (orc and ok["arct"] and A["arct"] == A["duck"]) else "neither==oracle")
        return "INDEX-SELF", f"{what};{o};" + "+".join(NAMES[e] for e in diff), {}
    if ok["duck"] and ok["lite"]:
        if A["duck"] == A["lite"]:
            bad = [e for e in arcs if not ok[e] or A[e] != A["duck"]]
            if bad: return "CANDIDATE", ("arc-error" if not all(ok[e] for e in bad) else "wrong-answer") + ":" + "+".join(NAMES[b] for b in bad), {}
            return "AGREE", "", {}
        # oracles differ
        a = A["arct"] if ok["arct"] else None
        if a is None: return "NOTE", "oracles-differ;arc-error", {}
        sub = "lite-differs" if a == A["duck"] else "duck-differs" if a == A["lite"] else "all-differ"
        return "NOTE", sub, {}
    if not ok["duck"] and not ok["lite"]:
        return ("ERR", "all-error", {}) if not ok["arct"] else ("NOTE", "arc-answers-oracles-error", {})
    ans = "lite" if ok["lite"] else "duck"
    if ok["arct"] and A["arct"] == A[ans]: return "NOTE", f"{'duck' if ans == 'lite' else 'lite'}-error;arc==other", {}
    return "NOTE", f"{'duck' if ans == 'lite' else 'lite'}-error;arc-differs", {}
def main():
    qf, P = sys.argv[1], sys.argv[2]
    qs = [json.loads(l) for l in open(qf, encoding="utf-8")]
    R = {e: jl(f"{P}.{e}.jsonl") for e in ARCV + ["duck", "lite"]}
    cnt = collections.Counter(); bt = collections.defaultdict(collections.Counter); subs = collections.Counter()
    with open(f"{P}.class.jsonl", "w", encoding="utf-8") as o:
        for q in qs:
            rec = {e: R[e].get(q["id"]) for e in R}
            if any(r is None for r in rec.values()): cls, sub = "ERR", "missing-result"
            else: cls, sub, _ = classify(rec, q.get("ordered", False))
            cnt[cls] += 1; bt[q["tmpl"]][cls] += 1; subs[(cls, sub)] += 1
            o.write(json.dumps({"id": q["id"], "tmpl": q["tmpl"], "q": q["q"], "s": q["s"], "ordered": q.get("ordered", False), "class": cls, "sub": sub}, ensure_ascii=False) + "\n")
    print("COUNTS", dict(cnt))
    if "-v" in sys.argv:
        for t, c in sorted(bt.items()): print(f"  {t:16s}", dict(c))
        for (c, s), n in sorted(subs.items()):
            if c != "AGREE": print(f"  SUB {c} / {s}: {n}")
if __name__ == "__main__": main()

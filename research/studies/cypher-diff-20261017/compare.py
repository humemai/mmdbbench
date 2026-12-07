#!/usr/bin/env python3
"""compare.py QUERIES PREFIX   -> PREFIX.class.jsonl + prints counts.  Reads PREFIX.{arc,neo,lad}.jsonl
Classes: AGREE, CANDIDATE (neo==lad!=arc, or arc errors while neo==lad answer), CAND_NEO_ONLY (lad errors, arc!=neo),
NOTE (other disagreement), ERROR (an engine other than arc errors where others answer), SKIP (TOOBIG), ALLERR."""
import json, math, re, sys, collections, os

def jl(p):
    out = {}
    try:
        for l in open(p, encoding="utf-8"):
            if l.strip():
                try: r = json.loads(l)
                except Exception: m = l[:20]; continue
                out[r["id"]] = r
    except FileNotFoundError: pass
    return out

def num(x):
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)): return ("f", repr(x))
    if abs(x) < 1e-12: x = 0.0   # absolute floor: avg() noise around 0
    return ("n", float(x), isinstance(x, int))

RID = {}
def cell(v, sortl):
    if v is None: return None
    if isinstance(v, str) and re.fullmatch(r"#\d+:\d+", v):
        b, p = v[1:].split(":"); k = int(b) * (1 << 47) + int(p)
        if k in RID: return ("node", RID[k])
    if isinstance(v, bool): return ("b", v)
    if isinstance(v, (int, float)): return num(v)
    if isinstance(v, str): return ("s", v)
    if isinstance(v, list):
        l = [cell(x, sortl) for x in v]
        return ("l", tuple(sorted(l, key=repr) if sortl else l))
    if isinstance(v, dict):
        if "id" in v: return ("node", v["id"])
        # ArcadeDB wraps the vertex as {"@rid":..,"@type":..,"id":..}; the other engines as above
        return ("map", tuple(sorted((k, cell(x, sortl)) for k, x in v.items() if not k.startswith("@"))))
    return ("?", repr(v))

def skey(c):
    if isinstance(c, tuple) and len(c) == 3 and c[0] == "n": return ("n", c[1] if c[2] else float("%.6g" % c[1]))
    if isinstance(c, tuple): return tuple(skey(x) for x in c)
    return c

class Rows:
    """canonical rows, equal under rel 1e-9 / abs 1e-12 number tolerance"""
    def __init__(self, rs): self.rs = rs
    @staticmethod
    def ceq(a, b):
        if isinstance(a, tuple) and isinstance(b, tuple):
            if len(a) == 3 and len(b) == 3 and a[0] == "n" and b[0] == "n":
                return math.isclose(a[1], b[1], rel_tol=1e-9, abs_tol=1e-12)
            return len(a) == len(b) and all(Rows.ceq(x, y) for x, y in zip(a, b))
        return a == b
    def __eq__(self, o): return len(self.rs) == len(o.rs) and all(Rows.ceq(x, y) for x, y in zip(self.rs, o.rs))

def canon(rows, cols, ordered, sortl):
    rs = [tuple(cell(r.get(c), sortl) for c in cols) for r in rows]
    return Rows(rs if ordered else sorted(rs, key=lambda t: repr(skey(t))))

def main():
    qf, P = sys.argv[1], sys.argv[2]
    qs = [json.loads(l) for l in open(qf, encoding="utf-8")]
    rm = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "ridmap.arc.jsonl")
    if os.path.exists(rm):
        for l in open(rm):
            for row in json.loads(l).get("rows", []): RID[row["rid"]] = row["id"]
    R = {e: jl(f"{P}.{e}.jsonl") for e in ("arc", "neo", "lad")}
    cnt = collections.Counter(); bytmpl = collections.defaultdict(collections.Counter); errs = collections.Counter()
    with open(f"{P}.class.jsonl", "w", encoding="utf-8") as o:
        for q in qs:
            rec = {e: R[e].get(q["id"]) for e in R}
            ordered = q.get("ordered", False) and "ORDER BY" in q["q"]
            sortl = "collect(" in q["q"]
            if any(r is None for r in rec.values()):
                cls, sub, det = "ERROR", "missing-result", {e: (r is None) for e, r in rec.items()}
            else:
                ok = {e: r["ok"] for e, r in rec.items()}
                if any((not r["ok"]) and r["err"] == "TOOBIG" for r in rec.values()): cls, sub, det = "SKIP", "toobig", {}
                else:
                    # LadybugDB returns INT128 (sum of INT64) as a decimal string: convert a column when Neo4j has numbers there
                    if rec["lad"]["ok"] and rec["neo"]["ok"]:
                        for c in {c for row in rec["lad"]["rows"] for c in row}:
                            lv = [row.get(c) for row in rec["lad"]["rows"] if row.get(c) is not None]
                            nv = [row.get(c) for row in rec["neo"]["rows"] if row.get(c) is not None]
                            if lv and nv and all(isinstance(x, str) and re.fullmatch(r"-?\d+", x) for x in lv) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in nv):
                                for row in rec["lad"]["rows"]:
                                    if isinstance(row.get(c), str): row[c] = int(row[c])
                    cols = sorted({c for r in rec.values() if r["ok"] for row in r["rows"] for c in row if not c.startswith("@")})
                    A = {e: canon(r["rows"], cols, ordered, sortl) for e, r in rec.items() if r["ok"]}
                    bad = [e for e in rec if not ok[e]]
                    det = {e: rec[e]["err"][:200] for e in bad}
                    if not bad:
                        a, n, l = A["arc"], A["neo"], A["lad"]
                        if a == n == l: cls, sub = "AGREE", ""
                        elif n == l: cls, sub = "CANDIDATE", "wrong-answer"
                        elif a == n: cls, sub = "NOTE", "lad-differs"
                        elif a == l: cls, sub = "NOTE", "neo-differs"
                        else: cls, sub = "NOTE", "all-differ"
                    elif bad == ["arc"]:
                        if A["neo"] == A["lad"]: cls, sub = ("CANDIDATE", "arc-timeout" if det["arc"] == "TIMEOUT" else "arc-error")
                        else: cls, sub = "NOTE", "arc-error-oracles-differ"
                    elif bad == ["lad"]:
                        if A["arc"] == A["neo"]: cls, sub = "ERROR", "lad-unsupported"
                        else: cls, sub = "CAND_NEO_ONLY", "lad-error-arc-differs"
                    elif len(bad) == 3: cls, sub = "ALLERR", ""
                    else: cls, sub = "ERROR", "+".join(bad) + "-error"
            if cls in ("ERROR", "ALLERR", "CAND_NEO_ONLY") or sub.startswith("arc"):
                for e, t in det.items():
                    errs[(e, t.split(":")[0][:40] + ":" + (t.split(":", 1)[1][:70] if ":" in t else ""))] += 1
            cnt[cls] += 1; bytmpl[q["tmpl"]][cls] += 1
            o.write(json.dumps({"id": q["id"], "tmpl": q["tmpl"], "q": q["q"], "ordered": ordered, "class": cls, "sub": sub, "det": det}, ensure_ascii=False) + "\n")
    print("COUNTS", dict(cnt))
    if "-v" in sys.argv:
        for t, c in sorted(bytmpl.items()): print(f"  {t:12s}", dict(c))
        for (e, t), n in errs.most_common(40): print(f"  ERR {e} x{n}: {t}")
main()

#!/usr/bin/env python3
"""compare_w.py CASES PREFIX [-v]  -> PREFIX.class.jsonl + counts.   Reads PREFIX.{arc,arcauto,neo,lad}.jsonl (arcauto optional).
Per engine: ok flag, rows (only when the query has RETURN), final graph as multisets of (labels, props) and (type, src, dst, props); ids never compared.
Classes: AGREE | CANDIDATE (Neo4j == Ladybug != ArcadeDB) | NEO_ONLY (Ladybug errors, ArcadeDB != Neo4j; a note) | NOTE | LAD_UNSUPPORTED (Ladybug errors, ArcadeDB == Neo4j) | SETUP | SKIP
PARTIAL_ARC = ArcadeDB query failed and its graph != the seeded start graph (always a candidate)."""
import json, sys, collections

def jl(p):
    out = {}
    try:
        for l in open(p, encoding="utf-8"):
            if l.strip():
                try: r = json.loads(l)
                except Exception: continue
                out[r["id"]] = r
    except FileNotFoundError: pass
    return out

def cv(v, sortl=False):
    if v is None: return None
    if isinstance(v, bool): return ["b", v]
    if isinstance(v, (int, float)): return ["n", float("%.9g" % v)]
    if isinstance(v, str): return ["s", v]
    if isinstance(v, list):
        l = [cv(x, sortl) for x in v]
        return ["l", sorted(l, key=lambda x: json.dumps(x)) if sortl else l]
    if isinstance(v, dict): return ["m", sorted([k, cv(x, sortl)] for k, x in v.items() if x is not None and not k.startswith("@"))]
    return ["?", repr(v)]
D = lambda x: json.dumps(x, sort_keys=True)
def node(l, p): return D([sorted(l or []), cv(p or {})])
def graph(rec):
    ns = sorted(node(n.get("l"), n.get("p")) for n in rec.get("nodes", []))
    rs = sorted(D([r.get("t"), node(r.get("al"), r.get("ap")), node(r.get("bl"), r.get("bp")), cv(r.get("rp") or {})]) for r in rec.get("rels", []))
    return (ns, rs)
def start_graph(seed):
    nodes = seed["nodes"]; ns = sorted(node([l], p) for l, p in nodes)
    rs = sorted(D([t, node([nodes[a][0]], nodes[a][1]), node([nodes[b][0]], nodes[b][1]), cv({} if w is None else {"w": w})]) for a, t, b, w in seed["rels"])
    return (ns, rs)
def rows(rec, sortl):
    return sorted(D(sorted([c, cv(v, sortl)] for c, v in r.items() if v is not None and not c.startswith("@"))) for r in rec.get("rows", []))
def view(rec, sortl):
    if rec is None or "rb_err" in rec or "setup_err" in rec or rec.get("timeout"): return None
    return {"ok": rec["ok"], "g": graph(rec), "rows": rows(rec, sortl) if rec["ok"] else None, "err": rec.get("err", "")[:160]}
def same(a, b, ret):
    return a["ok"] == b["ok"] and a["g"] == b["g"] and (not a["ok"] or not ret or a["rows"] == b["rows"])
def sub(a, n, ret):
    if a["ok"] != n["ok"]: return "arc-error" if not a["ok"] else "arc-accepts"
    if a["g"] != n["g"]: return "graph"
    return "rows"

def main():
    qf, P = sys.argv[1], sys.argv[2]
    cases = [json.loads(l) for l in open(qf, encoding="utf-8") if l.strip()]
    R = {e: jl(f"{P}.{e}.jsonl") for e in ("arc", "arcauto", "neo", "lad")}
    cnt = collections.Counter(); bytm = collections.defaultdict(collections.Counter); partial = collections.Counter()
    with open(f"{P}.class.jsonl", "w", encoding="utf-8") as o:
        for c in cases:
            # labels(n): openCypher leaves the order unspecified (2026-10-18: a fresh Neo4j container returned another order)
            sortl = "collect(" in c["q"] or "keys(" in c["q"] or "labels(" in c["q"]; ret = c["ret"] and not (" RETURN 1 / 0 AS _e" in c["q"])
            st = start_graph(c["seed"]); npre = len(c["seed"]["nodes"]); rpre = len(c["seed"]["rels"])
            V = {e: view(R[e].get(c["id"]), sortl) for e in R}
            pre_bad = {e: R[e][c["id"]].get("pre") != [npre, rpre] for e in ("arc", "neo") if c["id"] in R[e] and "pre" in R[e][c["id"]]}
            flags = []
            if any(pre_bad.values()): cls, sb = "SETUP", "pre-graph " + ",".join(e for e, b in pre_bad.items() if b)
            elif V["arc"] is None or V["neo"] is None: cls, sb = "SKIP", "arc/neo missing or timeout"
            else:
                a, n, l = V["arc"], V["neo"], V["lad"]
                if not a["ok"] and a["g"] != st: flags.append("PARTIAL_ARC")
                if not n["ok"] and n["g"] != st: flags.append("PARTIAL_NEO")
                lok = l is not None and "pre" not in R["lad"][c["id"]] or (l is not None)
                if R["lad"].get(c["id"], {}).get("setup_err") or l is None: l = None
                if same(a, n, ret):
                    if l is None or not l["ok"] and not n["ok"] or same(l, n, ret): cls, sb = ("AGREE" if (l is not None or not n["ok"]) else "LAD_UNSUPPORTED"), ""
                    elif not l["ok"]: cls, sb = "LAD_UNSUPPORTED", ""
                    else: cls, sb = "NOTE", "lad-differs"
                else:
                    sb = sub(a, n, ret)
                    if l is not None and l["ok"] == n["ok"] and same(l, n, ret): cls = "CANDIDATE"
                    elif l is not None and l["ok"] and same(l, a, ret): cls = "NOTE"; sb = "neo-differs " + sb
                    elif l is None or not l["ok"]: cls = "NEO_ONLY"
                    else: cls = "NOTE"; sb = "all-differ " + sb
            # the auto-commit ArcadeDB run: only the failing-query atomicity matters here
            aa = V["arcauto"]
            if aa is not None and not aa["ok"] and aa["g"] != st: flags.append("PARTIAL_ARC_AUTO")
            if aa is not None and V["arc"] is not None and not same(aa, V["arc"], ret): flags.append("AUTO_DIFFERS_FROM_TX")
            for f in flags: partial[f] += 1
            cnt[cls] += 1; bytm[c["tmpl"]][cls] += 1
            o.write(json.dumps({"id": c["id"], "tmpl": c["tmpl"], "q": c["q"], "setup": c["setup"], "class": cls, "sub": sb, "flags": flags,
                                "arc_err": (V["arc"] or {}).get("err"), "neo_err": (V["neo"] or {}).get("err"), "lad_err": (V["lad"] or {}).get("err") if V["lad"] else (R["lad"].get(c["id"]) or {}).get("setup_err")}, ensure_ascii=False) + "\n")
    print("COUNTS", dict(cnt)); print("FLAGS", dict(partial))
    if "-v" in sys.argv:
        for t, cc in sorted(bytm.items()): print(f"  {t:24s}", dict(cc))
if __name__ == "__main__": main()

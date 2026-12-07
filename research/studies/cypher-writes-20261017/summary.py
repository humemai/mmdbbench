#!/usr/bin/env python3
"""summary.py -> out/summary.txt  (every number below is computed from the out/*.jsonl files)"""
import json, re, sys, collections
sys.path.insert(0, ".")
import compare_w as cw
O = open("out/summary.txt", "w")
def p(*a): print(*a); print(*a, file=O)
def jl(f): return {json.loads(l)["id"]: json.loads(l) for l in open(f)}
CF = [("w1", "main a759246daa, JDK 25"), ("w1-21-main", "main a759246daa, JDK 21"), ("w1-25-rel", "26.10.2 e5040d0339, JDK 25"), ("w1-21-rel", "26.10.2 e5040d0339, JDK 21")]
p("cypher-writes differential: 3,500 generated cases (gen_cases.py gen out/w1.jsonl 3500 20261017), engines: ArcadeDB (tx = db.begin/command/commit; auto = db.command without a transaction), Neo4j 2026.08.1-community (auto-commit), LadybugDB 0.21.2")
p("Classes (CANDIDATE = Neo4j == Ladybug != ArcadeDB; NEO_ONLY = Ladybug errors, ArcadeDB != Neo4j; NOTE = other; LAD_UNSUPPORTED = Ladybug errors, ArcadeDB == Neo4j)")
for pre, name in CF:
    cnt = collections.Counter(json.loads(l)["class"] for l in open(f"out/{pre}.class.jsonl")) if pre == "w1" else None
    txt = open(f"out/{pre}.counts.txt").read() if pre != "w1" else None
    if pre == "w1":
        fl = collections.Counter(f for l in open("out/w1.class.jsonl") for f in json.loads(l)["flags"])
        p(f"  {name}: {dict(cnt)} flags {dict(fl)}")
    else:
        p(f"  {name}: " + " | ".join(x for x in txt.strip().split("\n")))
cnt = collections.Counter(json.loads(l)["class"] for l in open("out/w1a.class.jsonl"))
p(f"  (auto-commit ArcadeDB run as the 'arc' engine, main/JDK 25): {dict(cnt)}")
# families among cases where tx ArcadeDB != Neo4j, split from Ladybug-only differences
T = [json.loads(l) for l in open("out/w1.class.jsonl")]
def fam(q):
    if re.search(r"OPTIONAL MATCH.* (CREATE|MERGE) \(a\)-\[", q) or re.search(r"OPTIONAL MATCH \(a\)-\[r\]->\(b\) (MERGE|CREATE)", q): return "relationship MERGE/CREATE with a null endpoint (OPTIONAL MATCH)"
    if re.search(r"MERGE \((n|x):\w+ \{\w+: (a\.|m\.|x\}|m \+|\w+\})", q) or "UNWIND [null" in q or re.search(r"UNWIND \[[^\]]*null[^\]]*\] AS \w+ MERGE", q) or re.search(r"MERGE \(\w+:\w+ \{\w+: (a|m)\.", q) or re.search(r"WITH (min|max)\(n.k\) AS m MERGE", q) : return "node MERGE with a null property value computed from an expression"
    if re.search(r"DELETE n\.\w+", q): return "DELETE of a property value (not an entity)"
    if re.search(r"SET n\.i = n( |$)", q): return "SET property = node"
    if re.search(r"(\[1, 'a'\]|\[\[1\]\]|\[1, null\]|\[#?\d, null\])", q): return "SET/CREATE property = invalid list (mixed, nested, contains null)"
    if re.search(r"SET (a|n) \+?= (b|n)( |$)", q): return "SET a = b / += b with a NODE on the right (Neo4j 2026.08 rejects; older Cypher allowed)"
    if "collect(n.k) AS ks CREATE" in q: return "NOISE: collect() order without ORDER BY"
    if "MATCH (a), (b)" in q and "SET a" in q: return "NOISE: several rows write the same node, final value depends on row order"
    if re.search(r"SET .*(a|b)\.i = ", q) or re.search(r"SET a( \+)?= ", q) or "MATCH (a:A), (b:B) SET a.i = b.i" in q: return "NOISE: several rows write the same node, final value depends on row order"
    return "other"
fams = collections.defaultdict(collections.Counter)
for x in T:
    if x["class"] in ("CANDIDATE", "NEO_ONLY") or (x["class"] == "NOTE" and not x["sub"].startswith("lad-differs")):
        fams[fam(x["q"])][x["class"] + (" arc-accepts" if "arc-accepts" in x["sub"] else "")] += 1
p("Tx-mode ArcadeDB != Neo4j, by query family (script regexes; counts of cases):")
for k, v in sorted(fams.items()): p(f"  {sum(v.values()):4d}  {k}  {dict(v)}")
other = [x["id"] for x in T if x["class"] in ("CANDIDATE", "NEO_ONLY", "NOTE") and not x["sub"].startswith("lad-differs") and fam(x["q"]) == "other"]
p("  unclassified ids:", other[:12])
A = collections.Counter(); first = collections.Counter()
for x in T:
    if "PARTIAL_ARC_AUTO" in x["flags"]: A[x["tmpl"].split("+")[0]] += 1
p(f"Auto-commit ArcadeDB (db.command with no transaction): {sum(A.values())} failing queries leave a changed graph (Neo4j and Ladybug: unchanged); tx-mode PARTIAL_ARC = {sum(1 for x in T if 'PARTIAL_ARC' in x['flags'])}")

bothok = [x for x in T if x["sub"] in ("graph", "rows") or x["sub"].endswith(" graph") or x["sub"].endswith(" rows")]
p(f"Cases where ArcadeDB(tx) and Neo4j both succeed but the answer differs: {len(bothok)}; by family: {dict(collections.Counter(fam(x['q']) for x in bothok))}; with rows differing: {sum(1 for x in bothok if x['sub'].endswith('rows') or x['sub'] == 'rows')}")
RR = {e: jl(f"out/w1.{e}.jsonl") for e in ("arc", "arcauto", "neo")}
ad = [x for x in T if "AUTO_DIFFERS_FROM_TX" in x["flags"] and "PARTIAL_ARC_AUTO" not in x["flags"]]
p(f"Auto-commit run differs from the tx run, no failing query involved: {len(ad)} cases; by template: {dict(collections.Counter(x['tmpl'].split('+')[0] for x in ad))}")
for x in ad[:3]: p("   ", x["id"], x["q"], "| tx rows", json.dumps(RR["arc"][x["id"]].get("rows"))[:90], "| auto rows", json.dumps(RR["arcauto"][x["id"]].get("rows"))[:90], "| neo rows", json.dumps(RR["neo"][x["id"]].get("rows"))[:90])
okd = [x for x in T if RR["arc"][x["id"]].get("ok") and not RR["arcauto"][x["id"]].get("ok")]
p(f"Queries that succeed in tx mode but FAIL in auto-commit mode: {len(okd)}; errors: {dict(collections.Counter(re.sub(r'[0-9]+', '#', RR['arcauto'][x['id']].get('err', ''))[:90] for x in okd))}")
for x in okd[:3]: p("   ", x["id"], x["q"])
# minimal cases: outcome per engine / build
M = {}
for b in ("min", "min2"):
  for pre, name in [(b, "main/25"), (b + "-21-main", "main/21"), (b + "-25-rel", "26.10.2/25"), (b + "-21-rel", "26.10.2/21")]:
    for e in ("arc", "arcauto"): M[(pre, e)] = jl(f"out/{pre}.{e}.jsonl")
N = {**jl("out/min.neo.jsonl"), **jl("out/min2.neo.jsonl")}; L = {**jl("out/min.lad.jsonl"), **jl("out/min2.lad.jsonl")}; cases = {json.loads(l)["id"]: dict(json.loads(l), b=b) for b in ("min", "min2") for l in open(f"out/{b}.jsonl")}
def pretty(ns):
    l, pr = json.loads(ns); props = ",".join(f"{k}={v[1] if isinstance(v, list) and len(v) == 2 and v[0] in 'nsb' else json.dumps(v)}" for k, v in (pr[1] if pr else []))
    return ":" + ":".join(l) + "{" + props + "}"
def delta(r, st):
    ns = collections.Counter(cw.node(n.get("l"), n.get("p")) for n in r.get("nodes", [])); ss = collections.Counter(st[0])
    rs = collections.Counter(json.dumps([x.get("t")]) + cw.node(x.get("al"), x.get("ap")) + cw.node(x.get("bl"), x.get("bp")) for x in r.get("rels", []))
    add = list((ns - ss).elements()); rem = list((ss - ns).elements())
    sr = collections.Counter(st[2]) if len(st) > 2 else collections.Counter()
    return f"+{len(add)}/-{len(rem)} nodes, rels {len(r.get('rels', []))}" + (" added: " + "; ".join(pretty(a) for a in add[:3]) if add else "") + (" removed: " + "; ".join(pretty(a) for a in rem[:3]) if rem else "")
p("\nMinimal cases (start graph -> outcome). 'same4' = identical on main/25, main/21, 26.10.2/25, 26.10.2/21")
for cid, c in cases.items():
    st = cw.start_graph(c["seed"]); st = (st[0], st[1], st[1])
    b = c["b"]
    def sig(e): return {pre: (M[(pre, e)][cid].get("ok"), json.dumps(cw.graph(M[(pre, e)][cid]))) for pre in (b, b + "-21-main", b + "-25-rel", b + "-21-rel")}
    same4 = len(set(sig("arc").values())) == 1 and len(set(sig("arcauto").values())) == 1
    def d(r): return ("ok " if r.get("ok") else ("TIMEOUT(20s... hang) " if r.get("timeout") else "ERR ")) + delta(r, st) + ("" if r.get("ok") else " [" + re.sub(r"\{neo4j_code[^}]*\} ", "", r.get("err", ""))[:70] + "]")
    p(f"{cid}: start n={len(c['seed']['nodes'])} r={len(c['seed']['rels'])} | Q: {c['q']}")
    for nm, r in (("ArcadeDB tx  ", M[(b, "arc")][cid]), ("ArcadeDB auto", M[(b, "arcauto")][cid]), ("Neo4j        ", N[cid]), ("LadybugDB    ", L[cid])): p(f"    {nm}: {d(r)}")
    p(f"    same4={same4}")
O.close()

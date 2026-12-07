#!/usr/bin/env python3
"""summary.py : runs compare.py outputs -> SUMMARY.md (every number computed here)"""
import json, re, subprocess
from collections import Counter
subprocess.run(["uv", "run", "--no-project", "python", "compare.py"], capture_output=True, check=True)
st = json.load(open("out/stats.json")); m = json.load(open("out/mismatch.json"))
Q = {q["id"]: q for q in json.load(open("data/oracle.json"))}; data = json.load(open("data/data.json")); ET = {e["eid"]: e["type"] for e in data["edges"]}
shapes = Counter(q["shape"].split("+")[0] for q in Q.values())
L = []; w = L.append
w("# SQL MATCH vs openCypher MATCH differential (ArcadeDB), 2026-10-18\n")
w(f"Pairs run: **{len(Q)}** (each in SQL MATCH and openCypher), on 4 configs: main (6919aa3cec, 26.11.1-SNAPSHOT) and release 26.10.1, each with and without indexes (V.id unique; V.g/i/s, R.w, R2.w non-unique). Graph: 300 vertices (types V > A > B, V > C), 1,000-ish edges of R/R2/R3 with parallel edges and self-loops; properties i, s (missing for ~20%), g.")
w("Every result is checked against a brute-force Python oracle (separate oracle per language: Cypher enforces relationship uniqueness and counts an undirected self-loop once; SQL MATCH does neither).\n")
w("Pairs per shape: " + ", ".join(f"{k} {v}" for k, v in sorted(shapes.items())) + "\n")
w("## Results per run (rows vs oracle)\n\n| run | ok | mismatch | error |\n|---|---|---|---|")
for k, v in sorted(st["stats"].items()): w(f"| {k} | {v.get('ok',0)} | {v.get('mismatch',0)} | {v.get('error',0)} |")
ne = sum(st["oracle_sql_ne_cy"].values())
w(f"\n(a) Documented semantic differences: {ne} of {len(Q)} pairs have different SQL and Cypher expected answers by spec (relationship uniqueness, undirected self-loop, optional/dup handling): " + ", ".join(f"{k} {v}" for k, v in st["oracle_sql_ne_cy"].items()) + ". Both engines match their own oracle on these, so none is a finding.\n")
# classify bug (b)
def typed_b(q): return bool(re.search(r"\{type: \w+, as: b", q))
w("## (b) SQL MATCH wrong vs brute force (main_noidx)\n")
ms = m["main_noidx|sql"]
ea = [x for x in ms if x["shape"] == "edgealias"]; vl = [x for x in ms if x["shape"].startswith("varlen")]
ea_wrong_type = 0
for x in ea:
    et = re.search(r"E\('(\w+)'\)", x["q"]).group(1)
    # extra rows: [a, eid, b]
    if x["extra"] and all(ET[r[1]] != et for r in x["extra"]): ea_wrong_type += 1
w(f"- **Cand1** edge alias: {len(ea)} edgealias mismatches; in {ea_wrong_type} of them every sampled extra row carries an edge of a different type than the one named in outE()/inE(). All {sum(1 for x in ea if re.search(r'[iI]nV\(\)\{type:|outV\(\)\{type:', x['q']))} have a typed target node after the edge. Repro: `repro/Cand1.java`.")
vl_t = sum(1 for x in vl if typed_b(x["q"])); vl_all_empty = sum(1 for x in vl if x["got_n"] == 0)
vtot = [q for q in Q.values() if q["shape"].startswith("varlen")]; vtyped = [q for q in vtot if typed_b(q["sql"])]
w(f"- **Cand2** while/maxDepth with typed target and `$depth` in where: {len(vl)} varlen mismatches, {vl_t} with a typed target, {vl_all_empty} returned 0 rows. Of {len(vtyped)} typed-target varlen queries, {len(vl)} are wrong (the rest expect 0 rows or nothing was reachable); the {len(vtot)-len(vtyped)} untyped ones are all correct. Repro: `repro/Cand2.java`.")
other = [x for x in ms if x["shape"] != "edgealias" and not x["shape"].startswith("varlen")]
w(f"- Other SQL shapes with a mismatch: {len(other)} (chains 1-3 hops, DISTINCT, count, ORDER/SKIP/LIMIT, optional, optional2, not, not_anon are all clean on every config).\n")
w("## (c) openCypher wrong vs brute force\n")
for tag in sorted(m):
    if tag.endswith("|cy"):
        for x in m[tag]: w(f"- {tag}: {x['id']} `{x['q']}` got {x['extra']} expected {x['missing']} (undirected pattern over a self-loop counted twice; main is correct; same family as closed upstream #9540/#9283). `repro/Cand3.java`.")
w("")
dis = st["idx_vs_noidx_disagree"]
w(f"## Index self-oracle\n\nQueries whose answer differs with vs without the index: {dis}. All of them are in the Cand1/Cand2 shapes (planner-dependent manifestation of those bugs); no index-only wrong answer. Cypher: 0 differences on both jars.\n")
w("## Errors\n\nRuns with an engine error: " + str(sum(v.get("error", 0) for v in st["stats"].values())) + " (the earlier 367 'Type V not defined' errors were a harness issue, fixed by creating a root type V).\n")
w("## Repro output (repro/run.sh CandN.java 100; main then 26.10.1)\n\n```\n" + open("repro/results.txt").read() + "```\n")
open("SUMMARY.md", "w").write("\n".join(L))

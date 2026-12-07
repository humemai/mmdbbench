#!/usr/bin/env python3
"""Score the harness re-run (harness.sh) against Neo4j and between arms, streaming.

Run as:  taskset -c 12-15 bash -c 'ulimit -v 1500000; python3 cmp_stream.py'
(the result files are archived in out/harness-jsonl.tar.zst; extract into out/harness/ first)
Last run: max RSS 64 MB, 1.2 s; output out/harness/cmp_stream.out.

Replaces a first version (cmp_harness.py, deleted) that parsed every result file whole into Python objects.
Round s3 holds three unbounded variable-length queries (`MATCH (a {id: N})-[rs*]->(b)`, match-0104, -0150, -0173)
whose single result lines are 2.8 MB to 202 MB of JSON; parsing s3's Neo4j, before, and after files whole held
4.8 GB. This version reads each file in 1 MB chunks, hashes every line, and keeps a line's text only when it is
at most 4 MB; a longer line is compared by sha256 only.

For rounds s1-s5: (1) the label-expression (D2) and allShortestPaths (D6) queries, by the hunt's own bucket
rules (classify.py), that differ from Neo4j 2026.08.1 on each arm/JDK; (2) every query whose answer differs between
before and after on the same JDK, split into D2/D6 and other; (3) JDK 25 vs 21 on the same arm, the noise floor.
"""
import collections
import hashlib
import importlib.util
import json
import re
from pathlib import Path

V = Path(__file__).resolve().parent
H = V.parent / "hunt-cypher-20261003"
O = V / "out" / "harness"
spec = importlib.util.spec_from_file_location("cmp", H / "cmp.py")
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)
ROUNDS = ["s1", "s2", "s3", "s4", "s5"]
ARMS = ["neo4j", "before-25", "before-21", "after-25", "after-21"]
KEEP = 4 * 1024 * 1024


def lines(path):
    """yield (sha256, length, text or None) per line, never holding a line longer than KEEP."""
    with open(path, "rb") as f:
        h, n, buf = hashlib.sha256(), 0, []
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            parts = chunk.split(b"\n")
            for i, p in enumerate(parts):
                h.update(p)
                n += len(p)
                if buf is not None:
                    buf.append(p)
                    if n > KEEP:
                        buf = None
                if i < len(parts) - 1:
                    yield h.hexdigest(), n, (b"".join(buf).decode() if buf is not None else None)
                    h, n, buf = hashlib.sha256(), 0, []
        if n:
            yield h.hexdigest(), n, (b"".join(buf).decode() if buf is not None else None)


def bucket(t):
    if re.search(r":!|:%|!R|!S", t):
        return "D2"
    if "allShortestPaths" in t:
        return "D6"
    return "other"


def res(rec, qid):
    o = json.loads(rec[2])
    assert o["id"] == qid, (o["id"], qid)
    return o["res"]


def shape(r):
    if "rows" not in r:
        return "err"
    return f"rows {len(r['rows'])} distinct {len({json.dumps(x, sort_keys=True) for x in r['rows']})}"


vs_neo = {a: collections.Counter() for a in ARMS[1:]}
nq = collections.Counter()
neo_lines = []
pairs = [("before-25", "after-25"), ("before-21", "after-21"), ("before-25", "before-21"), ("after-25", "after-21")]
changed = {p: collections.Counter() for p in pairs}
change_lines = {p: [] for p in pairs}
total = 0
for r in ROUNDS:
    qs = [json.loads(l) for l in open(H / f"rounds/{r}/all.jsonl") if l.strip()]
    gens = {a: lines(O / f"{r}-{a}.jsonl") for a in ARMS}
    for q in qs:
        rec = {a: next(gens[a]) for a in ARMS}
        qid, t, b = q["id"], q["q"], bucket(q["q"])
        total += 1
        if b != "other":
            nb = res(rec["neo4j"], qid)
            if "Mixing label expression symbols" not in nb.get("err", ""):  # Neo4j rejects the mixed syntax
                nq[b] += 1
                for a in ARMS[1:]:
                    x = res(rec[a], qid)
                    c = cmp.compare(q, x, nb)
                    if c is not None:
                        vs_neo[a][b] += 1
                        neo_lines.append(f"   {a} {b} {r} {qid} {c}: {shape(x)} vs neo4j {shape(nb)}  {t[:140]}")
        for p in pairs:
            x, y = rec[p[0]], rec[p[1]]
            if x[0] == y[0]:
                continue
            if x[2] is None or y[2] is None:
                c = f"large line differs (sha256), {x[1]} vs {y[1]} bytes"
            else:
                c = cmp.compare(q, res(y, qid), res(x, qid))
                if c is None:
                    continue
            changed[p][b] += 1
            if b == "other" or p[0][:5] == p[1][:5]:
                change_lines[p].append(f"   {b} {r} {qid} {c}  {t[:140]}")
    for a in ARMS:
        assert next(gens[a], None) is None, (r, a, "extra lines")

print(f"queries compared: {total} over rounds {', '.join(ROUNDS)}")
print(f"\n== (1) D2 label-expression ({nq['D2']}) and D6 allShortestPaths ({nq['D6']}) queries that differ from Neo4j 2026.08.1")
for a in ARMS[1:]:
    print(f"{a}: D2 {vs_neo[a]['D2']} differ, D6 {vs_neo[a]['D6']} differ")
for l in neo_lines:
    print(l)
print("\n== (2) before vs after on the same JDK, and (3) JDK 25 vs 21 on the same arm, every query")
for p in pairs:
    print(f"{p[0]} vs {p[1]}: changed {dict(changed[p]) or 'none'}")
    for l in change_lines[p]:
        print(l)

#!/usr/bin/env python3
"""Score the harness re-run (harness.sh) against Neo4j 2026.08.1 and between arms, streaming.

Run as:  taskset -c 12-15 bash -c 'ulimit -v 1500000; python3 cmp_stream.py > out/harness/cmp_stream.out'
Adapted from ../verify-8992-8995-20261004/cmp_stream.py: every result file is read in 1 MB chunks, every line is hashed,
and a line's text is kept only when it is at most 4 MB (round s3 holds unbounded variable-length queries whose single
result lines run to 202 MB); a longer line is compared by sha256 only and is not scored against Neo4j.

Buckets, by the query text (and, for D5, also by ArcadeDB's error message):
  D5  #8994  a parenthesized true/false/null inside a WHERE clause
  D7  #8996  a simple CASE (CASE <operand> WHEN ...)
  D10 #8998  a string literal holding U+1F600
  other      everything else
Reports: (1) per bucket, queries that differ from Neo4j on each arm/JDK; (2) every query whose answer changed between
before and after on the same JDK, each labelled fixed (now equals Neo4j), broke (equalled Neo4j before), or still
different; (3) JDK 25 vs 21 on the same arm, the noise floor.
Last run: max RSS 249 MB, 5.5 s (out/harness/cmp_stream.time). Result files: out/harness-jsonl.tar.zst holds every after
file and the t-round before files (zstd --long=31: extract with `zstd -dc --long=31 ... | tar -x`); the s-round before
files are byte-identical to the after files in ../verify-8992-8995-20261004/out/harness-jsonl.tar.zst (same build
0bb737d458, sha256 checked), and the Neo4j files are in ../hunt-cypher-20261003/out.tar.zst.
"""
import collections
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path

V = Path(__file__).resolve().parent
H = V.parent / "hunt-cypher-20261003"
O = Path(os.path.expanduser("~/hunt-work/verify-9158/harness"))
spec = importlib.util.spec_from_file_location("cmp", H / "cmp.py")
cmp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cmp)
ROUNDS = ["s1", "s2", "s3", "s4", "s5", "t1", "t2", "t3", "t4", "t5"]
ARMS = ["neo4j", "before-25", "before-21", "after-25", "after-21"]
KEEP = 4 * 1024 * 1024
PAREN_IN_WHERE = re.compile(r"\bWHERE\b(?:(?!\bRETURN\b|\bWITH\b).)*\((?:true|false|null)\)", re.I)
SIMPLE_CASE = re.compile(r"\bCASE\s+(?!WHEN\b)\S")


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
    if PAREN_IN_WHERE.search(t):
        return "D5"
    if SIMPLE_CASE.search(t):
        return "D7"
    if "\U0001F600" in t:
        return "D10"
    return "other"


def res(rec, qid):
    o = json.loads(rec[2])
    assert o["id"] == qid, (o["id"], qid)
    return o["res"]


def shape(r):
    if "rows" not in r:
        return "err " + r.get("err", "")[:90]
    s = json.dumps(r["rows"])
    return s if len(s) <= 160 else f"rows {len(r['rows'])}"


BUCKETS = ["D5", "D7", "D10", "other"]
nq = collections.Counter()
vs_neo = {a: collections.Counter() for a in ARMS[1:]}
unscored = collections.Counter()
pairs = [("before-25", "after-25"), ("before-21", "after-21"), ("before-25", "before-21"), ("after-25", "after-21")]
changed = {p: collections.Counter() for p in pairs}
change_lines = {p: [] for p in pairs}
neo_lines = []
total = 0
for r in ROUNDS:
    qs = [json.loads(l) for l in open(H / f"rounds/{r}/all.jsonl") if l.strip()]
    gens = {a: lines(O / f"{r}-{a}.jsonl") for a in ARMS}
    for q in qs:
        rec = {a: next(gens[a]) for a in ARMS}
        qid, t = q["id"], q["q"]
        total += 1
        b = bucket(t)
        if b == "other" and any(rec[a][2] is not None and "Single node pattern" in rec[a][2] for a in ARMS[1:]):
            b = "D5"
        nq[b] += 1
        diff_neo = {}
        if rec["neo4j"][2] is None:
            unscored[b] += 1
        else:
            nb = res(rec["neo4j"], qid)
            for a in ARMS[1:]:
                if rec[a][2] is None:
                    diff_neo[a] = "large"
                    continue
                c = cmp.compare(q, res(rec[a], qid), nb)
                diff_neo[a] = c
                if c is not None:
                    vs_neo[a][b] += 1
                    if b != "other":
                        neo_lines.append(f"   {a} {b} {r} {qid} {c}: {shape(res(rec[a], qid))} vs neo4j {shape(nb)}  || {t[:150]}")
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
            if p[0][:5] != p[1][:5] and diff_neo:
                was, now = diff_neo.get(p[0]), diff_neo.get(p[1])
                verdict = "fixed" if was is not None and now is None else "BROKE" if was is None and now is not None else "still different from neo4j"
            else:
                verdict = "jdk"
            detail = ""
            if x[2] is not None and y[2] is not None:
                detail = f"  [{p[0]}: {shape(res(x, qid))}] [{p[1]}: {shape(res(y, qid))}]"
                if rec["neo4j"][2] is not None:
                    detail += f" [neo4j: {shape(res(rec['neo4j'], qid))}]"
            change_lines[p].append(f"   {verdict} {b} {r} {qid} {c}  || {t[:150]}{detail}")
    for a in ARMS:
        assert next(gens[a], None) is None, (r, a, "extra lines")

print(f"queries compared: {total} over rounds {', '.join(ROUNDS)}; per bucket {dict(nq)}")
print(f"lines too long to score against Neo4j (compared by sha256 only): {dict(unscored) or 'none'}")
print("\n== (1) queries that differ from Neo4j 2026.08.1, per bucket")
for a in ARMS[1:]:
    print(f"{a}: " + ", ".join(f"{b} {vs_neo[a][b]} of {nq[b]}" for b in BUCKETS))
for l in neo_lines:
    print(l)
print("\n== (2) before vs after on the same JDK, and (3) JDK 25 vs 21 on the same arm, every query")
for p in pairs:
    print(f"{p[0]} vs {p[1]}: changed {dict(changed[p]) or 'none'}")
    for l in change_lines[p]:
        print(l)

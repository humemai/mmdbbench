#!/usr/bin/env python3
"""REMOVE WHEN: the sql-temporal candidates are filed or dropped.  summary.py -> out-ea180479d7/summary.txt (numbers are computed from out-ea180479d7/main.* and out-ea180479d7/mini/*)"""
import json, re, collections, os, sys
os.chdir(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ".")
from norm import norm
E = {r["id"]: r for r in json.load(open("out-ea180479d7/data.json"))["E"]}
def jl(p): return {json.loads(l)["id"]: json.loads(l) for l in open(p, encoding="utf-8") if l.strip()}
A, D = jl("out-ea180479d7/main.arct.jsonl"), jl("out-ea180479d7/main.duck.jsonl"); out = []
def P(*a): out.append(" ".join(str(x) for x in a))
cls = [json.loads(l) for l in open("out-ea180479d7/main.class.jsonl", encoding="utf-8")]
P("== queries by class (JDK 25, main a759246daa; typed, index-before-load, index-after-load all run) =="); P(dict(collections.Counter(c["class"] for c in cls)))
P("== constructs (template families) and their class counts =="); fam = collections.defaultdict(collections.Counter)
for c in cls: fam[re.sub(r"-(d1|d2|t0|t1|t2|t3)$", "", c["tmpl"])][c["class"]] += 1
for k, v in sorted(fam.items()): P(f"  {k:14s}", dict(v), "queries:", sum(v.values()))
def cause(tm, s, a_err, i, side=None):
    s = E[i].get("s") if i in E else None
    return s
tally = collections.Counter(); qs = collections.defaultdict(set); ex = {}
for c in cls:
    if c["class"] != "CANDIDATE": continue
    a, d = A[c["id"]], D[c["id"]]; t = c["tmpl"]
    if not a["ok"]:
        k = "C5 DATE.format with a time pattern: arc error " + re.sub(r"\d+", "N", a["err"]).split(":")[0] if t.startswith(("fmt", "groupfmt")) else "C6 (a - b) with a DATETIME_NANOS operand, gap over 292 years: arc error " + a["err"][:40] if t.startswith("diff") else "other-arc-error " + a["err"][:60]
        tally[k] += 1; qs[k].add(c["id"]); ex.setdefault(k, (c["q"], a["err"])); continue
    da = {r.get("id"): r for r in a["rows"]}; dd = {r.get("id"): r for r in d["rows"]}
    if t.startswith("colcmp"):
        k = "C1 DATE vs DATETIME column comparison (arc true where DuckDB false)"; n = len(set(da) ^ set(dd)); tally[k] += n; qs[k].add(c["id"]); ex.setdefault(k, (c["q"], "")); continue
    rows = sorted(set(da) ^ set(dd)) if "v" not in (a["rows"][:1] or [{}])[0] and "v" not in (d["rows"][:1] or [{}])[0] else [i for i in da if i in dd and norm(da[i].get("v")) != norm(dd[i].get("v"))]
    for i in rows:
        s = E[i].get("s", "")
        if t == "diffnull": k = "N1 date - NULL keeps the date (source comment says intended)"
        elif t == "diff": k = "UNCLASSIFIED diff value difference"
        elif re.fullmatch(r"\d{4}-\d\d-\d\d", s) and s[:4] == "0000": k = "C4 year 0000: asDate() gives LocalDate 0000-01-01, asDate(pattern) gives null"
        elif re.fullmatch(r"\d{4}-(02-(29|30)|04-31)", s): k = "C2 invalid day clamped to month end instead of null/error"
        elif s.endswith(" 24:00:00"): k = "C3 asDateTime(pattern) accepts 24:00:00 as next-day midnight"
        elif s != s.strip() or re.fullmatch(r"\d{4}-\d-\d", s): k = "N2 DuckDB lenient (padding/whitespace), arc strict"
        else: k = "UNCLASSIFIED " + t + " " + repr(s)
        tally[k] += 1; qs[k].add(c["id"]); ex.setdefault(k, (c["q"][:140], s))
P("== distinct causes among CANDIDATE queries (differing rows, or queries for errors) ==");
for k, v in sorted(tally.items()): P(f"  {v:5d} rows/queries in {len(qs[k]):3d} queries  {k}   e.g. {ex[k]}")
if os.path.exists("out-ea180479d7/mini/table.txt"): P("== minimal cases (build x JDK) =="); P(open("out-ea180479d7/mini/table.txt").read())
open("out-ea180479d7/summary.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))

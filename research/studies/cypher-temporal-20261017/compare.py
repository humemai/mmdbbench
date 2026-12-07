#!/usr/bin/env python3
"""REMOVE WHEN: the temporal candidates are filed or dropped.
compare.py QUERIES OUTPFX TAG -> OUTPFX.TAG.class.jsonl, OUTPFX.TAG.cand.txt, prints counts.  Reads OUTPFX.neo.jsonl and OUTPFX.arc.TAG.jsonl.

Classes (per query; one expression yields .v, or .s and .k):
  AGREE      both answer, same answer
  CANDIDATE  Neo4j answers and ArcadeDB gives a different value (sub wrong-answer, numtype) or errors (sub arc-error, arc-timeout)
  NOTE       ArcadeDB answers where Neo4j errors
  BOTHERR    both error (messages are not compared)
  DRIVER     the Python Neo4j driver itself failed (not a Neo4j answer; ignored)

Normalisations, the only ones (all representation, none hides a value):
  1. Cells are [type, text]. ArcadeDB Long/Integer/Short/Byte are INTEGER, Double/Float are FLOAT (compared with rel 1e-9, abs 1e-12; NaN equals NaN);
     an INTEGER against a FLOAT with the same number is kept as sub 'numtype'.
  2. Temporal TYPE is compared through the '.k' query: Neo4j valueType(x) ('DATE NOT NULL', 'LOCAL TIME NOT NULL', 'ZONED TIME NOT NULL',
     'LOCAL DATETIME NOT NULL', 'ZONED DATETIME NOT NULL', 'DURATION NOT NULL') against the Java class ArcadeDB returns for x
     (CypherDate, CypherLocalTime, CypherTime, CypherLocalDateTime, CypherDateTime, any class named *Duration*; also LocalDate/LocalTime/OffsetTime/LocalDateTime/ZonedDateTime/OffsetDateTime). Another class is 'UNMAPPED:<class>' and counts as a difference.
  3. Temporal VALUES are compared as the text of toString(x) in the same engine (the '.s' query); the Python/Java objects are never compared, so no driver or JDK
     representation enters. The Neo4j driver cannot hold years outside 1..9999, which is why.
  4. Row order is compared only when the query has ORDER BY (field 'ordered'); otherwise rows are compared as sorted lists.
  5. Error messages are not compared; only error versus answer.
  6. NOT a normalisation: a wrong-answer whose only difference is a missing ':00' seconds field or padded fraction zeros in the text gets sub 'tostring-format' so that it stays one
     pattern and does not hide other differences; it is still counted as CANDIDATE.
"""
import json, math, sys, collections

def jl(p):
    out = {}
    for l in open(p, encoding="utf-8"):
        if l.strip():
            try: r = json.loads(l)
            except Exception: continue
            out[r["id"]] = r
    return out

NEO_KIND = {"DATE": "DATE", "LOCAL TIME": "LOCALTIME", "ZONED TIME": "TIME", "LOCAL DATETIME": "LOCALDATETIME", "ZONED DATETIME": "DATETIME", "DURATION": "DURATION", "NULL": "NULL"}
def arc_kind(t):
    c = t[len("other:"):].rsplit(".", 1)[-1]
    if t == "null": return "NULL"
    for k, v in (("CypherLocalDateTime", "LOCALDATETIME"), ("CypherDateTime", "DATETIME"), ("CypherDate", "DATE"), ("CypherLocalTime", "LOCALTIME"), ("CypherTime", "TIME"), ("LocalDateTime", "LOCALDATETIME"), ("LocalDate", "DATE"), ("LocalTime", "LOCALTIME"), ("OffsetTime", "TIME"), ("ZonedDateTime", "DATETIME"), ("OffsetDateTime", "DATETIME")):
        if c == k: return v
    if "Duration" in c: return "DURATION"
    return "UNMAPPED:" + c

def num(s):
    s = s.strip()
    return {"NaN": float("nan"), "nan": float("nan"), "Infinity": float("inf"), "-Infinity": float("-inf"), "inf": float("inf"), "-inf": float("-inf")}.get(s) if s in ("NaN", "nan", "Infinity", "-Infinity", "inf", "-inf") else float(s)

def norm(c, kindq, eng):
    t, v = c
    if kindq:
        if eng == "neo": return ("kind", NEO_KIND.get(v.replace(" NOT NULL", ""), "NEO:" + v) if t == "str" else "NEO:" + t)
        return ("kind", arc_kind(t) if t.startswith("other:") or t == "null" else "ARC:" + t)
    if t == "int": return ("int", int(v))
    if t == "float": return ("float", num(v))
    if t == "list": return ("list", tuple(norm(x, False, eng) for x in v))
    return (t, v)

def ceq(a, b):
    if a[0] == "float" and b[0] == "float":
        return (math.isnan(a[1]) and math.isnan(b[1])) or math.isclose(a[1], b[1], rel_tol=1e-9, abs_tol=1e-12) or a[1] == b[1]
    if a[0] == "list" and b[0] == "list": return len(a[1]) == len(b[1]) and all(ceq(x, y) for x, y in zip(a[1], b[1]))
    return a == b

def rows(r, kindq, eng, ordered):
    rs = [tuple(sorted((k, norm(c, kindq, eng)) for k, c in row.items())) for row in r["rows"]]
    return rs if ordered else sorted(rs, key=repr)

def req(a, b):
    return len(a) == len(b) and all(len(x) == len(y) and all(p[0] == q[0] and ceq(p[1], q[1]) for p, q in zip(x, y)) for x, y in zip(a, b))

import re
PADRE = re.compile(r"(?<![+\-\d:])(\d{2}:\d{2})(?![:\d])")
FRACRE = re.compile(r"(\d{2}:\d{2}:\d{2})\.(\d*?)0*(?!\d)")
def fix_frac(s): return FRACRE.sub(lambda m: m.group(1) + ("." + m.group(2) if m.group(2) else ""), s)
def lcell(c):
    if c[0] == "str": return ("str", fix_frac(PADRE.sub(r"\1:00", c[1])))
    if c[0] == "list": return ("list", tuple(lcell(x) for x in c[1]))
    return c
def lenient(rs):
    """sub-classification only (never changes AGREE): text that differs only by a missing ':00' seconds field (ArcadeDB '12:30', Neo4j '12:30:00') and/or fraction digits padded to 3/6/9 (ArcadeDB '.100', Neo4j '.1')"""
    return [tuple((k, lcell(v)) for k, v in row) for row in rs]

def show(r, kindq, eng, ordered):
    if not r["ok"]: return "ERR " + r["err"][:110]
    rs = rows(r, kindq, eng, ordered)
    s = "; ".join(",".join(f"{k}={v[0]}:{v[1]}" for k, v in row) for row in rs[:4])
    return s + (f" ...(+{len(rs)-4} rows)" if len(rs) > 4 else "")

def main():
    qf, P, tag = sys.argv[1], sys.argv[2], sys.argv[3]
    qs = [json.loads(l) for l in open(qf, encoding="utf-8") if l.strip()]
    N, A = jl(f"{P}.neo.jsonl"), jl(f"{P}.arc.{tag}.jsonl")
    cnt = collections.Counter(); sub = collections.Counter(); groups = collections.defaultdict(list)
    with open(f"{P}.{tag}.class.jsonl", "w", encoding="utf-8") as o:
        for q in qs:
            n, a = N.get(q["id"]), A.get(q["id"])
            kindq = q["id"].endswith(".k"); ordered = bool(q.get("ordered"))
            if n is None or a is None: cls, sb = "MISSING", ("neo" if n is None else "arc")
            elif not n["ok"] and n["err"].startswith("DRIVER"): cls, sb = "DRIVER", ""
            elif not n["ok"] and not a["ok"]: cls, sb = "BOTHERR", ""
            elif n["ok"] and not a["ok"]: cls, sb = "CANDIDATE", "arc-timeout" if a["err"] == "TIMEOUT" else "arc-error"
            elif not n["ok"] and a["ok"]: cls, sb = "NOTE", "arc-answers-neo-errors"
            else:
                ra, rn = rows(a, kindq, "arc", ordered), rows(n, kindq, "neo", ordered)
                if req(ra, rn): cls, sb = "AGREE", ""
                else:
                    cls, sb = "CANDIDATE", "wrong-answer"
                    if lenient(ra) == lenient(rn) and req(lenient(ra), lenient(rn)): sb = "tostring-format"
                    elif len(ra) == len(rn) == 1 and len(ra[0]) == len(rn[0]) == 1 and {ra[0][0][1][0], rn[0][0][1][0]} == {"int", "float"} and math.isclose(float(ra[0][0][1][1]), float(rn[0][0][1][1])): sb = "numtype"
            cnt[cls] += 1; sub[(cls, sb)] += 1
            rec = {"id": q["id"], "tmpl": q["tmpl"], "q": q["q"], "class": cls, "sub": sb}
            if cls in ("CANDIDATE", "NOTE"):
                rec["arc"] = show(a, kindq, "arc", ordered); rec["neo"] = show(n, kindq, "neo", ordered)
                key = (cls, sb, q["tmpl"], (a["err"].split(":")[0] + ": " + a["err"].split(":", 1)[-1][:60]) if not a["ok"] else "")
                groups[key].append(rec)
            o.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with open(f"{P}.{tag}.cand.txt", "w", encoding="utf-8") as o:
        for key, recs in sorted(groups.items(), key=lambda kv: (kv[0][0], -len(kv[1]))):
            o.write(f"=== {key[0]} / {key[1]} / {key[2]} / {key[3]}  x{len(recs)}\n")
            for r in recs[:4]: o.write(f"  {r['id']}  {r['q']}\n      arc: {r['arc']}\n      neo: {r['neo']}\n")
    print(tag, "queries", len(qs), "COUNTS", dict(cnt))
    print(tag, "SUB", {f"{c}/{s}": n for (c, s), n in sorted(sub.items()) if s})

main()

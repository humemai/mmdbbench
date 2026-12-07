#!/usr/bin/env python3
"""REMOVE WHEN: the sql-temporal candidates are filed or dropped.
compare.py QUERIES PREFIX  -> PREFIX.class.jsonl + counts.  Reads PREFIX.{arct,arci,arcp,duck}.jsonl
Classes: INDEX-SELF (typed != idx or idxpost), CANDIDATE (duck ok; typed differs or errors), NOTE (duck errors), UNSUP (typed: unknown function/syntax), AGREE, ERR (both error).
Values are canonicalised: temporal strings -> 'YYYY-MM-DD' (date) or 'YYYY-MM-DD HH:MM:SS[.frac]' (trailing fraction zeros dropped); '#LocalDate:x' / '#LocalDateTime:x' unwrapped; numbers by value."""
import json, re, sys, collections
V = ["arct", "arci", "arcp"]
TS = re.compile(r"^(-?\d{4,})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d)(?:\.(\d+))?)?)?(?:\[Date\])?$")
def norm(v):
    if isinstance(v, str):
        w = v
        for p in ("#LocalDate:", "#LocalDateTime:"): w = w[len(p):] if w.startswith(p) else w
        m = TS.match(w)
        if m:
            y, mo, d, h, mi, s, fr = m.groups()
            if h is None: return ("d", f"{y}-{mo}-{d}")
            return ("t", f"{y}-{mo}-{d} {h}:{mi}:{s or '00'}" + ("." + fr.rstrip("0") if fr and fr.rstrip("0") else ""))
        return ("s", v)
    if isinstance(v, bool): return ("n", int(v))
    if isinstance(v, (int, float)): return ("n", float(v) if isinstance(v, float) and not v.is_integer() else int(v))
    if v is None: return None
    return ("?", repr(v))
def canon(rows, ordered):
    cols = sorted({c for r in rows for c in r})
    rs = [tuple(norm(r.get(c)) for c in cols) for r in rows]
    return rs if ordered else sorted(rs, key=repr)
def jl(p):
    out = {}
    for l in open(p, encoding="utf-8"):
        if l.strip(): r = json.loads(l); out[r["id"]] = r
    return out
UNSUP = re.compile(r"Unknown function|Unknown method|mismatched input|no viable alternative|extraneous input|syntax error", re.I)
def same(a, b, o):
    if a["ok"] != b["ok"]: return False
    return (not a["ok"]) or canon(a["rows"], o) == canon(b["rows"], o)
qs = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]; P = sys.argv[2]
R = {e: jl(f"{P}.{e}.jsonl") for e in V + ["duck"]}
cnt = collections.Counter(); bt = collections.defaultdict(collections.Counter); sub = collections.Counter()
with open(f"{P}.class.jsonl", "w", encoding="utf-8") as o:
    for q in qs:
        rec = {e: R[e].get(q["id"]) for e in R}; od = q["ordered"]
        if any(r is None for r in rec.values()): cls, sb = "ERR", "missing"
        else:
            t, d = rec["arct"], rec["duck"]
            if any(not same(t, rec[e], od) for e in ("arci", "arcp")):
                cls, sb = "INDEX-SELF", "+".join(e for e in ("arci", "arcp") if not same(t, rec[e], od)) + (";idx==duck" if all(same(rec[e], d, od) for e in ("arci", "arcp")) else ";typed==duck" if same(t, d, od) else "")
            elif not t["ok"] and UNSUP.search(t["err"]): cls, sb = "UNSUP", t["err"].split("\n")[0][:60]
            elif not d["ok"]: cls, sb = ("ERR", "both") if not t["ok"] else ("NOTE", "duck-error")
            elif same(t, d, od): cls, sb = "AGREE", ""
            else: cls, sb = "CANDIDATE", "arc-error" if not t["ok"] else "wrong-answer"
        cnt[cls] += 1; bt[q["tmpl"]][cls] += 1; sub[(cls, sb)] += 1
        o.write(json.dumps({**{k: q[k] for k in ("id", "tmpl", "q", "s", "ordered")}, "class": cls, "sub": sb}, ensure_ascii=False) + "\n")
print("COUNTS", dict(cnt))
for t, c in sorted(bt.items()): print(f"  {t:16s}", dict(c))
for (c, s), n in sorted(sub.items()):
    if c != "AGREE": print(f"  SUB {c} / {s}: {n}")

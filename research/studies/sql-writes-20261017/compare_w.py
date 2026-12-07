#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""compare_w.py CASES PREFIX [-v] -> PREFIX.class.jsonl + counts.  Reads PREFIX.{arc,arci,arcc,arcci,duck,lite}.jsonl
arc/arci = ArcadeDB (no index / indexes), exception leaves db.transaction (rollback); arcc/arcci = same with the exception caught INSIDE the transaction, which then commits.
Per engine key = (ok, affected count, final state of T,U,V,W as multisets).  LIMIT cases: key = (ok, count, rows per table, number of rows changed).
Classes (priority): SETUP | INDEX-SELF (arc != arci) | CANDIDATE (duck == lite, arc or arci differs; sub = err/ok/state/count) | NOTE (duck != lite) | UNSUP (ArcadeDB syntax/unknown) | AGREE
PARTIAL-CAUGHT (extra flag, counted apart): the oracles error (state unchanged) and arcc/arcci left a changed state."""
import json, re, sys, collections
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from known_w import known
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
def nv(v):
    if v is None: return None
    if isinstance(v, bool): return ("b", v)
    if isinstance(v, (int, float)):
        f = float(v); return ("n", int(f) if f.is_integer() else round(f, 9))
    return ("s", v)
def ms(rows): return sorted((tuple(nv(x) for x in r) for r in rows), key=repr)
def st(post): return {t: ms(post.get(t, [])) for t in "TUVW"}
def changed(pre, post):
    c = collections.Counter(map(repr, ms(pre))); c.subtract(collections.Counter(map(repr, ms(post))))
    return sum(v for v in c.values() if v > 0)
def key(r, lim, kind):
    if r.get("read_err") or r.get("setup_err"): return ("BAD", r.get("read_err") or r.get("setup_err"))
    ok = r["ok"]; cnt = (r["cnt"] if r.get("cnt", -1) >= 0 else r.get("nres", 0)) if ok else None
    if kind == "ins" and "nres" in r and ok and r.get("cnt", -1) < 0: cnt = r["nres"]
    s = st(r["post"])
    if lim: return (ok, cnt, {t: len(s[t]) for t in s})   # LIMIT without ORDER BY: which rows is undefined, so only the count and the table sizes
    return (ok, cnt, s)
UNSUP = re.compile(r"syntax|ParseException|Unknown function|Unknown method|mismatched input|no viable|extraneous|not supported|CommandSQLParsingException|Encountered", re.I)
def sub(a, o):
    if a[0] != o[0]: return "arc-err" if not a[0] else "arc-ok"
    if len(a) > 2 and a[2] != o[2]: return "state"
    return "count"
def main():
    cases = [json.loads(l) for l in open(sys.argv[1], encoding="utf-8")]; P = sys.argv[2]
    R = {e: jl(f"{P}.{e}.jsonl") for e in ("arc", "arci", "arcc", "arcci", "duck", "lite")}
    cnt = collections.Counter(); subs = collections.Counter(); bt = collections.defaultdict(collections.Counter); partial = collections.Counter()
    with open(f"{P}.class.jsonl", "w", encoding="utf-8") as o:
        for c in cases:
            pl = []; rec = {e: R[e].get(c["id"]) for e in R}; lim = c.get("lim", False); kind = c["kind"]
            if any(rec[e] is None for e in ("arc", "arci", "duck", "lite")): cls, sb = "SETUP", "missing"
            elif any(rec[e].get("setup_err") for e in ("arc", "arci")): cls, sb = "SETUP", "arc-setup-err: " + (rec["arc"].get("setup_err") or rec["arci"].get("setup_err"))[:80]
            elif rec["arc"].get("err") == "TIMEOUT" or rec["arci"].get("err") == "TIMEOUT": cls, sb = "TIMEOUT", ("arc" if rec["arc"].get("err") == "TIMEOUT" else "") + ("+arci" if rec["arci"].get("err") == "TIMEOUT" else "")
            elif any(st(rec[e]["pre"]) != st(rec["duck"]["pre"]) for e in ("arc", "arci", "lite")): cls, sb = "SETUP", "pre-state-differs"
            else:
                K = {e: key(rec[e], lim, kind) for e in ("arc", "arci", "duck", "lite")}
                orc = K["duck"] == K["lite"]; osd = orc and K["duck"][0] is not None
                if K["arc"] != K["arci"]:
                    cls = "INDEX-SELF"; sb = sub(K["arc"], K["arci"]) + (";arc==oracle" if orc and K["arc"] == K["duck"] else ";arci==oracle" if orc and K["arci"] == K["duck"] else ";neither==oracle" if orc else ";oracles-differ")
                elif not orc: cls, sb = "NOTE", ("oracle-error-differs" if K["duck"][0] != K["lite"][0] else "oracles-differ-state")
                elif K["arc"] == K["duck"]: cls, sb = "AGREE", ""
                else:
                    sb = sub(K["arc"], K["duck"])
                    if not rec["arc"]["ok"] and UNSUP.search(rec["arc"].get("err", "")) and K["duck"][0]: cls, sb = "UNSUP", rec["arc"]["err"][:60]
                    else: cls = "KNOWN" if known(c) else "CANDIDATE"
                if "arcc" in rec and rec["arcc"] and rec["arcci"] and cls in ("AGREE", "CANDIDATE", "INDEX-SELF", "NOTE"):
                    for e in ("arcc", "arcci"):
                        if e in rec and rec[e] and not rec[e].get("setup_err") and rec[e].get("err") != "TIMEOUT":
                            ke = key(rec[e], lim, kind)
                            if ke[0] is False and orc and K["duck"][0] is False and ke[2:] != K["duck"][2:]: partial[(e, c["tmpl"])] += 1; pl.append(e)
            cnt[cls] += 1; subs[(cls, sb)] += 1; bt[c["tmpl"]][cls] += 1
            o.write(json.dumps({"id": c["id"], "tmpl": c["tmpl"], "arc": c["arc"], "class": cls, "sub": sb, "partial": pl}) + "\n")
    print("COUNTS", dict(cnt))
    if "-v" in sys.argv:
        for t, cc in sorted(bt.items()): print(f"  {t:14s}", dict(cc))
        for (cl, sb), n in sorted(subs.items()):
            if cl != "AGREE": print(f"  SUB {cl} / {sb}: {n}")
        print("  PARTIAL-CAUGHT", dict(partial))
main()

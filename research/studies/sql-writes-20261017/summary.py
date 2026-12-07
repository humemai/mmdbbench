#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""summary.py -> out/summary.txt (every number comes from the result files; the hand-written triage is read from triage.txt)"""
import json, os, re, subprocess, sys, collections
O = "out"
def jl(p): return {json.loads(l)["id"]: json.loads(l) for l in open(p, encoding="utf-8") if l.strip()} if os.path.exists(p) else {}
out = []
def w(s=""): out.append(s)
w("sql-writes-20261017: differential test of ArcadeDB SQL writes against SQLite and DuckDB"); w("")
w("== Full run (out/w2.*): cases, classes, per-template counts, signatures (compare_w.py -v output)")
w(open(f"{O}/w2.counts.txt").read().rstrip()); w("")
w("== Candidate families (fam_w.py)")
w(subprocess.run([sys.executable, "-I", "fam_w.py", f"{O}/w2.jsonl", f"{O}/w2"], capture_output=True, text=True).stdout.rstrip()); w("")
cfgs = [("final", "main a759246daa JDK25"), ("final-21-main", "main a759246daa JDK21"), ("final-25-rel", "26.10.2 e5040d0339 JDK25"), ("final-21-rel", "26.10.2 e5040d0339 JDK21")]
LAB = {"final": "main/25", "final-21-main": "main/21", "final-25-rel": "26.10.2/25", "final-21-rel": "26.10.2/21"}
cs = jl(f"{O}/final.jsonl"); R = {p: jl(f"{O}/{p}.class.jsonl") for p, _ in cfgs}
w("== Minimal cases (fresh database per case): class per build/JDK, then the answers"); w("   builds: " + "; ".join(f"{LAB[p]}={n}" for p, n in cfgs)); w("")
def ch(r, pre):
    return {t: sorted(r["post"][t], key=repr) for t in "TUVW" if sorted(r["post"][t], key=repr) != sorted(pre[t], key=repr)}
def ans(r, pre):
    if r is None: return "n/a"
    if "post" not in r: return str(r.get("err"))
    return ("ok" if r["ok"] else "ERR " + str(r.get("err"))[:70]) + f" cnt={r.get('cnt') if r.get('cnt', -1) >= 0 else r.get('nres')} changed={ch(r, pre)}"
E = {e: jl(f"{O}/final.{e}.jsonl") for e in ("arc", "arci", "duck", "lite")}
for i, c in cs.items():
    w(f"{i}: {c['arc']}" + (f"   [oracle SQL: {c['std']}]" if c['std'] != c['arc'] else ""))
    w("   start rows: " + json.dumps({t: v for t, v in c["rows"].items() if v}))
    w("   class: " + "  ".join(f"{LAB[p]}={R[p].get(i, {}).get('class', 'n/a')}" for p, _ in cfgs))
    pre = E["duck"][i]["pre"]
    for e, n in (("lite", "SQLite"), ("duck", "DuckDB"), ("arc", "ArcadeDB main/JDK25"), ("arci", "ArcadeDB main/JDK25 +index")): w(f"   {n:27s}: {ans(E[e].get(i), pre)}")
    if R["final"].get(i, {}).get("partial"): w("   caught-in-transaction mode: statement error was caught inside db.transaction and the transaction committed -> state differs from the oracles' unchanged state in " + ",".join(R["final"][i]["partial"]))
    w("")
if os.path.exists("triage.txt"): w("== Triage (hand-written)"); w(open("triage.txt").read().rstrip()); w("")
w("== Processes"); w("containers started by this run (all --rm, all swd-arc-*): " + str(len(open(f"{O}/containers.txt").read().split())) + " names in out/containers.txt")
w("PIDs started: " + open(f"{O}/pids.txt").read().replace("\n", " "))
open(f"{O}/summary.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out)[:300])

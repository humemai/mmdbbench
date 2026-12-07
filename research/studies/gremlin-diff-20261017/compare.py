# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# compare.py RESULTS.jsonl OUTDIR  -> classes + out/summary.txt + candidates.jsonl
# Oracle = TinkerGraph. arc = ArcadeDB schemaless, arcx = ArcadeDB with declared property types and LSM indexes.
import json, sys, re, collections, os
res, outdir = sys.argv[1], sys.argv[2]
SEV = ["CANDIDATE", "ARC-ERROR-ONLY", "TINKER-ERROR-ONLY", "TIMEOUT", "BOTH-ERROR", "AGREE-TYPE", "AGREE"]
def cl(t, a):
    if "OutOfMemory" in (t.get("c", "") + a.get("c", "")): return "TIMEOUT"
    if t["s"] == "timeout" or a["s"] == "timeout": return "TIMEOUT"
    if t["s"] == "ok" and a["s"] == "ok":
        return ("AGREE" if t["hs"] == a["hs"] else "AGREE-TYPE") if t["h"] == a["h"] else "CANDIDATE"
    if t["s"] == "ok": return "ARC-ERROR-ONLY"
    if a["s"] == "ok": return "TINKER-ERROR-ONLY"
    return "BOTH-ERROR"
def shape(q):
    q = re.sub(r'"[^"]*"', "S", q); q = re.sub(r'(?<![\w.])-?\d+(\.\d+)?[Ld]?', "N", q); return re.sub(r"N(,N)+", "N..", q)
def steps(q): return " ".join(sorted(set(re.findall(r"(?:\.|__\.|P\.|TextP\.)(\w+)\(", q))))
rows = [json.loads(l) for l in open(res)]
cnt = {e: collections.Counter() for e in ("arc", "arcx", "arcg", "any")}
by = collections.defaultdict(list); empty = collections.Counter(); out = []
for r in rows:
    c = {e: cl(r["tink"], r[e]) for e in ("arc", "arcx", "arcg")}
    c["any"] = min(c.values(), key=SEV.index)
    for e in cnt: cnt[e][c[e]] += 1
    r["cls"] = c
    if c["any"] == "AGREE" and r["tink"]["n"] == 0: empty["empty"] += 1
    if c["any"] in ("CANDIDATE", "ARC-ERROR-ONLY", "TINKER-ERROR-ONLY"): by[c["any"]].append(r)
L = [f"results: {res}   queries: {len(rows)}   AGREE with empty result: {empty['empty']}", ""]
L.append("%-20s %8s %8s %8s %8s" % ("class", "arc", "arcx", "arcg", "any"))
for k in SEV: L.append("%-20s %8d %8d %8d %8d" % (k, cnt["arc"][k], cnt["arcx"][k], cnt["arcg"][k], cnt["any"][k]))
tk_err = collections.Counter(r["tink"].get("c", "") + ": " + re.sub(r"\d+", "N", r["tink"].get("m", ""))[:110] for r in rows if r["cls"]["any"] == "BOTH-ERROR" and r["tink"]["s"] == "err")
L += ["", "BOTH-ERROR, top TinkerGraph messages (generator health):"] + [f"  {n:5d}  {m}" for m, n in tk_err.most_common(12)]
with open(os.path.join(outdir, "candidates.jsonl"), "w") as co:
    for k in ("CANDIDATE", "ARC-ERROR-ONLY", "TINKER-ERROR-ONLY"):
        grp = collections.defaultdict(list)
        for r in by[k]:
            who = "+".join(e for e in ("arc", "arcx", "arcg") if r["cls"][e] == k)
            grp[(who, shape(r["q"]))].append(r)
            co.write(json.dumps({"id": r["id"], "class": k, "engines": who, "mode": r["mode"], "q": r["q"], "tink": r["tink"], "arc": r["arc"], "arcx": r["arcx"], "arcg": r["arcg"]}) + "\n")
        L += ["", f"== {k}: {len(by[k])} queries, {len(grp)} shapes (literals stripped); shortest example per shape, most frequent first =="]
        for (who, sh), rs in sorted(grp.items(), key=lambda kv: -len(kv[1]))[:60]:
            r = min(rs, key=lambda x: len(x["q"])); a = r[who.split("+")[0]]
            def short(x): return (x.get("v", x.get("c", "") + ": " + x.get("m", "")) if x["s"] == "ok" else x.get("c", "") + ": " + x.get("m", x["s"])).replace("\n", " | ")[:140]
            L.append(f"[{len(rs):4d}] ({who}) id={r['id']} {r['q']}\n        tink({r['tink']['s']},n={r['tink'].get('n', '-')}): {short(r['tink'])}\n        {who.split('+')[0]}({a['s']},n={a.get('n', '-')}): {short(a)}")
open(os.path.join(outdir, "summary.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L[:13]))

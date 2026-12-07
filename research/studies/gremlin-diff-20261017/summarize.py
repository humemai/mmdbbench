# REMOVE WHEN: the gremlin-diff candidates are filed or dropped.
# summarize.py -> out/summary.txt : class counts per run (every out/*/results.jsonl) and totals; numbers come from the result files only.
import json, glob, os, collections
SEV = ["CANDIDATE", "ARC-ERROR-ONLY", "TINKER-ERROR-ONLY", "TIMEOUT", "BOTH-ERROR", "AGREE-TYPE", "AGREE"]
def cl(t, a):
    if "OutOfMemory" in (t.get("c", "") + a.get("c", "")): return "TIMEOUT"
    if t["s"] == "timeout" or a["s"] == "timeout": return "TIMEOUT"
    if t["s"] == "ok" and a["s"] == "ok": return ("AGREE" if t["hs"] == a["hs"] else "AGREE-TYPE") if t["h"] == a["h"] else "CANDIDATE"
    if t["s"] == "ok": return "ARC-ERROR-ONLY"
    if a["s"] == "ok": return "TINKER-ERROR-ONLY"
    return "BOTH-ERROR"
rows_out = []; tot = collections.defaultdict(collections.Counter); dt = collections.Counter()
for f in sorted(glob.glob("out/*/results.jsonl")):
    tag = f.split("/")[1]
    if tag.startswith("mini"): continue
    build = "26.10.2 (e5040d0339)" if tag.startswith("v26102") else "upstream main 26.11.1-SNAPSHOT (a759246daa)"
    jdk = "21" if "-21-" in tag or tag.startswith("main21") else "25"
    c = {e: collections.Counter() for e in ("arc", "arcx", "arcg")}; n = 0
    for l in open(f):
        r = json.loads(l); n += 1
        for e in c:
            k = cl(r["tink"], r[e]); c[e][k] += 1
            if k == "AGREE-TYPE" and e == "arc":
                s = r["tink"].get("vs", r["tink"]["v"]) + r["arc"].get("vs", r["arc"]["v"])
                dt["OffsetDateTime(tink)->LocalDateTime(arc)" if "OffsetDateTime" in s and "LocalDateTime" in s else "truncated" if "...(" in s else "other"] += 1
    rows_out.append((tag, build, jdk, n, c))
    for e in c:
        tot[e].update(c[e]); tot[e]["queries"] += n
L = ["Gremlin differential test: TinkerGraph 3.8.2 (oracle) vs ArcadeDB, same seeded graph (200 V, 1000 E) and same seeded query strings, one JVM per run.",
     "arc = schemaless, arcx = declared property types + LSM indexes, arcg = arcx + graph analytical view (GAV). Classes use the loose comparison (int widths unified); AGREE-TYPE = equal values, different Java type.", ""]
hdr = "%-18s %-6s %-4s %6s | " % ("run", "JDK", "", "n") + " ".join("%-13s" % k[:13] for k in SEV)
L.append("per run, engine arc (arcx/arcg listed only when they differ from arc):"); L.append("%-16s %-4s %-22s %6s  %s" % ("run", "JDK", "build", "n", "  ".join(k for k in SEV)))
for tag, build, jdk, n, c in rows_out:
    L.append("%-16s %-4s %-22s %6d  %s" % (tag, jdk, build[:21], n, "  ".join("%s=%d" % (k, c["arc"][k]) for k in SEV if c["arc"][k])))
    for e in ("arcx", "arcg"):
        if c[e] != c["arc"]: L.append("%-16s       %-22s %6s  %s" % ("", e, "", "  ".join("%s=%d" % (k, c[e][k]) for k in SEV if c[e][k])))
L += ["", "totals over all runs:"]
for e in ("arc", "arcx", "arcg"): L.append("  %-5s queries=%d  %s" % (e, tot[e]["queries"], "  ".join("%s=%d" % (k, tot[e][k]) for k in SEV)))
L += ["", "AGREE-TYPE rows (engine arc) by kind: " + ", ".join("%s=%d" % kv for kv in dt.items())]
open("out/summary.txt", "w").write("\n".join(L) + "\n" + (open("out/notes.txt").read() if os.path.exists("out/notes.txt") else "")); print("\n".join(L))

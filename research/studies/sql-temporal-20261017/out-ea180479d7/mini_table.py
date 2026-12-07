import json, glob, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
Q = [json.loads(l) for l in open("mini/queries.jsonl")]
def jl(p): return {json.loads(l)["id"]: json.loads(l) for l in open(p) if l.strip()}
D = jl("out-ea180479d7/mini/duck.jsonl"); runs = sorted(glob.glob("out-ea180479d7/mini/*-jdk*-*.jsonl")); R = {os.path.basename(p)[:-6]: jl(p) for p in runs}
def show(r):
    if not r["ok"]: return "ERR " + r["err"].split(":")[0] + ":" + r["err"].split(":", 1)[1].strip()[:40] if ":" in r["err"] else "ERR " + r["err"][:40]
    return json.dumps([[str(v).replace("#LocalDate:", "").replace("#LocalDateTime:", "") for v in x.values()] if len(x) != 1 or "id" not in x else x["id"] for x in r["rows"]])
for q in Q:
    print(q["id"], q["tmpl"]); print("   DuckDB          :", show(D[q["id"]]))
    shown = {}
    for k, r in R.items(): shown.setdefault(show(r[q["id"]]), []).append(k)
    for s, ks in shown.items(): print("   ArcadeDB        :", s, " <- ", ",".join(ks))

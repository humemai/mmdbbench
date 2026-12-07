#!/usr/bin/env python3
# REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
"""Render FINDINGS.md from FINDINGS.tmpl.md plus out/arcade.jsonl and out/jvector.jsonl.
Tables are generated; prose cites numbers only through {{...}} placeholders so none is typed by hand.
  {{a:NAME:BEAM}}            ArcadeDB SQL vectorNeighbors recall@10 for variant NAME at efSearch BEAM
  {{ap:NAME:PATH:BEAM}}      ArcadeDB findNeighborsFromVectorApproximate recall (PATH = pqonly | rerank)
  {{ab:NAME:FIELD}}          ArcadeDB build/final field (build_s, vmhwm_mb, index_mb, heap_live_mb)
  {{j:GRAPH:SEARCH:MODE:BEAM}} jvector recall
  {{jb:GRAPH}}               jvector graph build seconds
  {{jf:FIELD}}                jvector final-event field (vmhwm_mb)
  {{jp:TAG:FIELD}}           jvector pq field (train_s, encode_s, codes_mb)
"""
import json, re, sys, pathlib
D = pathlib.Path(__file__).resolve().parent.parent
def rows(p):
    f = D / "out" / p
    return [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
A, J = rows("arcade.jsonl"), rows("jvector.jsonl")
j_final = next((r for r in J if r["event"] == "final"), {})
BEAMS = [10, 50, 100, 200, 400]
ORDER = ["none", "int8", "pq16", "pq32", "pq64", "pq32_tl500k"]
a_rec, a_ap, a_b, a_f = {}, {}, {}, {}
for r in A:
    e = r["event"]
    if e == "recall":
        if r["path"] == "sql_vectorNeighbors": a_rec[(r["name"], r["beam"])] = r["recall10"]
        else:
            kind = "rerank" if r["path"].endswith("exact_rerank_top10") else "pqonly"
            a_ap[(r["name"], kind, r["beam"])] = r["recall10"]
    elif e == "build": a_b[r["name"]] = r
    elif e == "final": a_f[r["name"]] = r
j_rec, j_gb, j_pq, j_disk = {}, {}, {}, []
for r in J:
    e = r["event"]
    if e == "recall": j_rec[(r["graph"], r["search"], r["mode"], r["beam"])] = r["recall10"]
    elif e == "graph_build": j_gb[r["graph"]] = r["build_s"]
    elif e == "pq": j_pq[r["tag"]] = r
    elif e == "disk": j_disk.append(r)
f4 = lambda x: "-" if x is None else f"{x:.4f}"
def md(head, body):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"] + ["| " + " | ".join(map(str, r)) + " |" for r in body])

def t_arcade_recall():
    body = [[n] + [f4(a_rec.get((n, b))) for b in BEAMS] for n in ORDER if (n, 100) in a_rec]
    return md(["ArcadeDB variant (SQL vectorNeighbors, k=10)"] + [f"efSearch {b}" for b in BEAMS], body)
def t_arcade_approx():
    body = []
    for n in ORDER:
        for kind, lab in (("pqonly", "PQ distances only (as the API returns)"), ("rerank", "same candidates re-ranked with exact fp32 distances (our emulation)")):
            if (n, kind, 10) in a_ap:
                body.append([n, lab] + [f4(a_ap.get((n, kind, b))) for b in BEAMS])
    return md(["variant", "findNeighborsFromVectorApproximate, top-10 of k' candidates"] + [f"k'={b}" for b in BEAMS], body)
def t_arcade_cost():
    body = []
    for n in ORDER:
        if n in a_b and n in a_f:
            b, f = a_b[n], a_f[n]
            body.append([n, f"{b['build_s']:.0f}", f"{f['index_files_bytes']/2**20:.0f}", f"{f['vmhwm_mb']}", f"{b['vmhwm_mb']}", f"{f['heap_live_mb']}"])
    return md(["variant", "CREATE INDEX seconds", "new index files on disk (MiB)", "JVM peak RSS after queries (MiB)", "peak RSS after build (MiB)", "live heap after queries (MiB)"], body)
def t_jv_recall():
    keys = []
    for (g, s, m, b) in j_rec:
        if (g, s, m) not in keys: keys.append((g, s, m))
    body = [[g, s, m] + [f4(j_rec.get((g, s, m, b))) for b in BEAMS] for (g, s, m) in keys]
    return md(["graph built from", "search scoring", "mode"] + [f"beam {b}" for b in BEAMS], body)
def t_jv_cost():
    body = [[g, f"{s:.0f}"] for g, s in j_gb.items()]
    t1 = md(["jvector graph (M=32, beam 100)", "build seconds"], body)
    body = [[t, p["m"], p["center"], f"{p['train_s']:.1f}", f"{p['encode_s']:.1f}", f"{p['codes_bytes']/2**20:.0f}", f"{p['codebook_bytes']/2**10:.0f}"] for t, p in j_pq.items()]
    t2 = md(["PQ", "subspaces", "centered", "train s", "encode s", "codes (MiB)", "codebooks (KiB)"], body)
    t3 = "\n".join(f"- {d['what']}: {d['bytes']/2**20:.0f} MiB" for d in j_disk)
    return t1 + "\n\n" + t2 + "\n\n" + t3
def sub(m):
    p = m.group(1).split(":")
    k = p[0]
    try:
        if k == "a": return f4(a_rec[(p[1], int(p[2]))])
        if k == "ap": return f4(a_ap[(p[1], p[2], int(p[3]))])
        if k == "ab":
            f = p[2]
            if f == "build_s": return f"{a_b[p[1]]['build_s']:.0f}"
            if f == "index_mb": return f"{a_f[p[1]]['index_files_bytes']/2**20:.0f}"
            return str(a_f[p[1]][f])
        if k == "j": return f4(j_rec[(p[1], p[2], p[3], int(p[4]))])
        if k == "jf": return str(j_final[p[1]])
        if k == "jb": return f"{j_gb[p[1]]:.0f}"
        if k == "jp":
            x = j_pq[p[1]]
            return f"{x['codes_bytes']/2**20:.0f}" if p[2] == "codes_mb" else f"{x[p[2]]:.0f}"
    except KeyError as e:
        return f"<missing {m.group(1)}>"
    return m.group(0)
tmpl = (D / "FINDINGS.tmpl.md").read_text()
for tag, fn in (("TABLE_ARCADE_RECALL", t_arcade_recall), ("TABLE_ARCADE_APPROX", t_arcade_approx), ("TABLE_ARCADE_COST", t_arcade_cost),
                ("TABLE_JV_RECALL", t_jv_recall), ("TABLE_JV_COST", t_jv_cost)):
    tmpl = tmpl.replace("{{" + tag + "}}", fn())
hdr = "<!-- REMOVE WHEN: the PQ diagnosis is written up upstream or dropped. -->\n"
out = re.sub(r"\{\{([^{}]+)\}\}", sub, tmpl)
(D / "FINDINGS.md").write_text(out)
(D / "out" / "tables.md").write_text(hdr + "\n\n".join(fn() for fn in (t_arcade_recall, t_arcade_approx, t_arcade_cost, t_jv_recall, t_jv_cost)))
print("wrote FINDINGS.md", "missing placeholders:", out.count("<missing"))

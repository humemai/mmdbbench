#!/usr/bin/env python3
"""Summarise results-clean/ (the one-at-a-time reruns of 2026-10-26) into markdown, so no number is typed by hand.

  summarize_clean.py                      print the README block (all tables) to stdout
  summarize_clean.py --readme README.md   replace the block between the BEGIN/END GENERATED markers in README.md
  summarize_clean.py --issue ISSUE-DRAFT.md   replace the two blocks (TABLE-GRAPHBATCH, TABLE-DOCS) in the issue draft

Reads results-clean/{native,jvm}-<mode>.jsonl (churn.py output) and results-clean/java-{batch,tx}.txt (GraphBatchChurnRepro.java output).
"""
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLEAN = os.path.join(HERE, "results-clean")
PAGE = 65536
MODES = ["gb-node", "gb-edgefirst", "sql-node"]
BACKENDS = ["native", "jvm"]


def load(backend, mode):
    path = os.path.join(CLEAN, f"{backend}-{mode}.jsonl")
    if not os.path.exists(path):
        return None
    meta, samples, final = None, [], None
    for line in open(path):
        o = json.loads(line)
        if "meta" in o:
            meta = o["meta"]
        elif "final" in o:
            final = o["final"]
        else:
            samples.append(o)
    return {"meta": meta, "samples": samples, "final": final}


def rank(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = rank(a), rank(b)
    ma, mb = statistics.mean(ra), statistics.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float("nan")


def graph_rows():
    rows = []
    for mode in MODES:
        for be in BACKENDS:
            d = load(be, mode)
            if not d:
                continue
            f, s = d["final"], d["samples"]
            link_mib = f["bucket_mib"].get("Link", 0.0)
            rounds = f["rounds"]
            kib_round = link_mib * 1024 / rounds
            rows.append({
                "mode": mode, "backend": be, "secs": round(f["t_s"]), "rounds": rounds, "link_mib": link_mib, "kib_round": kib_round,
                "pages_round": link_mib * 2**20 / PAGE / rounds, "total_mib": f["total_mib"], "live_node": f["live"]["Node"], "live_link": f["live"]["Link"],
                "p50_first": s[0]["round_p50_s"], "p50_last": s[-1]["round_p50_s"], "scan_first": s[0]["q_scan_link_ms"], "scan_last": f["q_scan_link_ms"],
                "hop_first": s[0]["q_edge2hop_ms"], "hop_last": f["q_edge2hop_ms"],
            })
    return rows


def java_rows():
    out = []
    pat = re.compile(r"mode=(\w+) round=(\d+) liveNodes=(\d+) liveEdges=(\d+) linkPages=(\d+) \(([\d.]+) MiB\)")
    for src, tmpl in (("JVM wheel jars (26.11.1-SNAPSHOT)", os.path.join(CLEAN, "java-{mode}.txt")),
                      ("Maven Central `arcadedb-engine` 26.10.2", os.path.join(HERE, "issue", "java-release-26.10.2-{mode}.txt"))):
        for mode in ("batch", "tx"):
            p = tmpl.format(mode=mode)
            if not os.path.exists(p):
                continue
            last = None
            for m in pat.finditer(open(p, errors="replace").read()):
                last = m
            if last:
                out.append({"src": src, "mode": last.group(1), "round": int(last.group(2)), "live_nodes": int(last.group(3)), "live_edges": int(last.group(4)),
                            "pages": int(last.group(5)), "mib": float(last.group(6))})
    return out


def table_graphbatch():
    g = graph_rows()
    t = ["| script (insert path, delete path) | backend | seconds | rounds | live Node / Link | Link bucket at the end (MiB) | KiB per round | pages per round | total directory (MiB) |", "|---|---|---|---|---|---|---|---|---|"]
    desc = {"gb-node": "`graph_batch`, `DELETE FROM Node`", "gb-edgefirst": "`graph_batch`, edges deleted first, then vertices", "sql-node": "SQL `CREATE VERTEX` / `CREATE EDGE`, `DELETE FROM Node`"}
    for r in g:
        t.append(f"| {desc[r['mode']]} | {r['backend']} | {r['secs']} | {r['rounds']} | {r['live_node']} / {r['live_link']} | {r['link_mib']:.2f} | {r['kib_round']:.1f} | {r['pages_round']:.2f} | {r['total_mib']:.1f} |")
    j = java_rows()
    t += ["", "Java repro (`GraphBatchChurnRepro.java`, JVM, 60-round window, 30 vertices and about 90 edges per round):", "",
          "| engine | edge creation | rounds | live vertices / edges | Link pages | Link bucket (MiB) |", "|---|---|---|---|---|---|"]
    for r in j:
        what = "`database.batch()` (GraphBatch)" if r["mode"] == "batch" else "`newEdge` in an ordinary transaction"
        t.append(f"| {r['src']} | {what} | {r['round']} | {r['live_nodes']} / {r['live_edges']} | {r['pages']} | {r['mib']:.1f} |")
    return "\n".join(t)


def table_timing():
    g = graph_rows()
    t = ["| script | backend | round p50, first minute (s) | round p50, last minute (s) | Link scan, first / last sample (ms) | 2-hop query, first / last sample (ms) |", "|---|---|---|---|---|---|"]
    for r in g:
        t.append(f"| {r['mode']} | {r['backend']} | {r['p50_first']:.4f} | {r['p50_last']:.4f} | {r['scan_first']:.2f} / {r['scan_last']:.2f} | {r['hop_first']:.3f} / {r['hop_last']:.3f} |")
    return "\n".join(t)


def docs_info():
    info = {}
    for be in BACKENDS:
        d = load(be, "docs-doc")
        if not d:
            continue
        s, f = d["samples"], d["final"]
        p50 = [x["round_p50_s"] for x in s]
        other = [x["other_files_mib"] for x in s]
        doc = [x["bucket_mib"].get("Doc", 0.0) for x in s]
        idx = []
        for x in s:
            idx.append(max([v for k, v in x["files_ge_1mib"].items() if "idx" in k] or [0.0]))
        ips = [x["rounds_in_interval"] for x in s]
        uct = [sum(v for k, v in x["files_ge_1mib"].items() if k.endswith(".uctidx")) for x in s]
        events = [k for k in range(1, len(s)) if other[k] < other[k - 1] - 5.0]  # a compaction: the index files shrink by more than 5 MiB in one minute
        info[be] = {"d": d, "t": [x["t_s"] for x in s], "p50": p50, "other": other, "doc": doc, "idx": idx, "uct": uct, "events": events, "rps": ips, "rounds": f["rounds"],
                    "rho_other": spearman(p50, other), "rho_t": spearman(p50, [x["t_s"] for x in s]), "rho_idx": spearman(p50, idx),
                    "q_index": (s[0]["q_index_ms"], f["q_index_ms"]), "q_scan": (s[0]["q_scan_doc_ms"], f["q_scan_doc_ms"]), "live": f["live"]["Doc"],
                    "doc_final": f["bucket_mib"].get("Doc", 0.0), "total_final": f["total_mib"], "secs": round(f["t_s"])}
    return info


def table_docs(part="all"):
    info = docs_info()
    t = ["| backend | seconds | rounds | live Doc | Doc bucket (MiB), min to max over samples | round p50 first to last sample (s) | other files (indexes, dictionary), first to last sample (MiB) | largest index file >= 1 MiB, first to last sample (MiB) | indexed query p50, first to last (ms) | Spearman: round p50 vs other files |", "|---|---|---|---|---|---|---|---|---|---|"]
    for be, i in info.items():
        t.append(f"| {be} | {i['secs']} | {i['rounds']} | {i['live']} | {min(i['doc']):.2f} to {max(i['doc']):.2f} | {i['p50'][0]:.4f} to {i['p50'][-1]:.4f} ({i['p50'][-1] / i['p50'][0]:.1f}x) | {i['other'][0]:.2f} to {i['other'][-1]:.2f} ({i['other'][-1] / i['other'][0]:.1f}x) | {i['idx'][0]:.1f} to {i['idx'][-1]:.1f} | {i['q_index'][0]:.2f} to {i['q_index'][1]:.2f} | {i['rho_other']:.2f} |")
    if part == "summary":
        return "\n".join(t)
    if part == "samples":
        t = []
    t += ["", "Native, per sample (60 s apart):", "", "| t (s) | rounds in the minute | round p50 (s) | other files (MiB) | largest index file (MiB) | Doc bucket (MiB) |", "|---|---|---|---|---|---|"]
    for be in ("native", "jvm"):
        if be not in info:
            continue
        i = info[be]
        if be == "jvm":
            t += ["", "JVM, per sample (60 s apart):", "", "| t (s) | rounds in the minute | round p50 (s) | other files (MiB) | largest index file (MiB) | Doc bucket (MiB) |", "|---|---|---|---|---|---|"]
        for k in range(len(i["t"])):
            t.append(f"| {i['t'][k]:.0f} | {i['rps'][k]} | {i['p50'][k]:.4f} | {i['other'][k]:.2f} | {i['idx'][k]:.1f} | {i['doc'][k]:.2f} |")
    return "\n".join(t)


def docs_facts():
    info = docs_info()
    lines = []
    for be, i in info.items():
        lines.append(f"- {be}: the Doc bucket stays at {min(i['doc']):.2f} to {max(i['doc']):.2f} MiB and the live set at {i['live']} documents, yet round p50 goes from {i['p50'][0]:.4f} s to {i['p50'][-1]:.4f} s ({i['p50'][-1] / i['p50'][0]:.1f}x), rounds per minute from {i['rps'][0]} to {i['rps'][-1]}, and the other files (the LSM index files) from {i['other'][0]:.2f} MiB to {i['other'][-1]:.2f} MiB ({i['other'][-1] / i['other'][0]:.1f}x). Spearman rank correlation of round p50 with the other-files size over {len(i['t'])} samples: {i['rho_other']:.2f} (with elapsed time alone: {i['rho_t']:.2f}).")
    for be, i in info.items():
        for k in i["events"]:
            lines.append(f"- {be}: between t={i['t'][k - 1]:.0f} s and t={i['t'][k]:.0f} s the index files shrink from {i['other'][k - 1]:.2f} MiB to {i['other'][k]:.2f} MiB (the unique index file `*.uctidx` from {i['uct'][k - 1]:.1f} MiB to {i['uct'][k]:.1f} MiB, consistent with a compaction that replaced it with a new file), and round p50 falls from {i['p50'][k - 1]:.4f} s to {i['p50'][k]:.4f} s, back to the level of the first minute ({i['p50'][0]:.4f} s). Then it rises again with the index files. That is a within-run control: the Doc bucket stays flat ({i['doc'][k - 1]:.2f} to {i['doc'][k]:.2f} MiB) and so does the live set.")
        if not i["events"]:
            lines.append(f"- {be}: no compaction in {i['secs']} s; the unique index file `*.uctidx` grows {i['uct'][0]:.1f} to {i['uct'][-1]:.1f} MiB for {i['live']} live keys.")
    return "\n".join(lines)


def java_block():
    return "```java\n" + open(os.path.join(HERE, "issue", "GraphBatchChurnRepro.java")).read().rstrip() + "\n```"


def readme_block():
    g = graph_rows()
    gb = {(r["mode"], r["backend"]): r for r in g}
    meta = load("native", "gb-node")["meta"]
    lines = []
    lines.append(f"Native: wheel `arcadedb {meta['version']}` (engine {meta['engine']}, source commit `{meta['source_commit'][:9]}`); JVM: wheel `arcadedb_jvm {meta['version']}`. One run at a time, cores {','.join(map(str, meta['affinity']))}, Python {meta['python']}, seed {meta['seed']}, window {meta['window_rounds']} rounds, {meta['nodes_per_round']} vertices and about {meta['nodes_per_round'] * meta['edge_attempts_per_node']} edges per round (`docs-doc`: {meta['docs_per_round']} documents per round). Generated by `summarize_clean.py` from `results-clean/` and `issue/`.")
    lines += ["", "### Space (graph scripts, 240 s each)", "", table_graphbatch(), ""]
    for be in BACKENDS:
        a, b = gb.get(("gb-node", be)), gb.get(("sql-node", be))
        if a and b:
            lines.append(f"- {be}: the `graph_batch` run ends with a {a['link_mib']:.1f} MiB Link bucket ({a['pages_round']:.2f} pages per round) for about {a['live_link']} live edges; the SQL run ends at {b['link_mib']:.2f} MiB ({b['pages_round']:.3f} pages per round) for about {b['live_link']}. The SQL path stays flat in both backends.")
    for be in BACKENDS:
        a, e = gb.get(("gb-node", be)), gb.get(("gb-edgefirst", be))
        if a and e:
            lines.append(f"- {be}: deleting the edges first changes nothing ({e['link_mib']:.1f} MiB against {a['link_mib']:.1f} MiB), so the delete order is not the cause.")
    lines += ["", "### Timings of the graph scripts (not a slowdown claim: see the `docs-doc` runs below)", "", table_timing(), "",
              "The Link bucket is up to " + f"{max(r['link_mib'] for r in g):.0f} MiB while a scan of it stays near " + f"{min(r['scan_last'] for r in g if r['mode'] != 'sql-node'):.1f} to {max(r['scan_last'] for r in g if r['mode'] != 'sql-node'):.1f} ms and the 2-hop query stays flat, so the extra pages are not read by those queries. Round p50 rises in every graph script, including the SQL one whose files are flat.", "",
              "### docs-doc, 900 s: does round p50 rise while the bucket stays flat?", "", table_docs(), "", docs_facts()]
    lines += ["", "What this supports: the slowdown does not need a large bucket (documents-only churn, flat bucket), and round p50 follows the size of the LSM index files, including the one compaction that the JVM run happened to have. What it does not show: why the index files grow for a flat live set, or whether index size is the only factor. No control run (index dropped, compaction forced at fixed intervals) was done, so this stays a lead."]
    return "\n".join(lines)


def replace_block(path, begin, end, body):
    text = open(path).read()
    pat = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.S)
    if not pat.search(text):
        sys.exit(f"markers {begin} / {end} not found in {path}")
    new = pat.sub(lambda m: begin + "\n" + body + "\n" + end, text, count=1)
    open(path, "w").write(new)


def main():
    a = sys.argv[1:]
    if not a:
        print(readme_block())
    elif a[0] == "--readme":
        replace_block(a[1], "<!-- BEGIN GENERATED: summarize_clean.py -->", "<!-- END GENERATED: summarize_clean.py -->", readme_block())
    elif a[0] == "--issue":
        replace_block(a[1], "<!-- BEGIN TABLE-GRAPHBATCH -->", "<!-- END TABLE-GRAPHBATCH -->", table_graphbatch())
        replace_block(a[1], "<!-- BEGIN TABLE-DOCS -->", "<!-- END TABLE-DOCS -->", table_docs("summary"))
        replace_block(a[1], "<!-- BEGIN TABLE-DOCS-SAMPLES -->", "<!-- END TABLE-DOCS-SAMPLES -->", table_docs("samples"))
        replace_block(a[1], "<!-- BEGIN DOCS-FACTS -->", "<!-- END DOCS-FACTS -->", docs_facts())
        replace_block(a[1], "<!-- BEGIN JAVA -->", "<!-- END JAVA -->", java_block())
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()

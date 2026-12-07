#!/usr/bin/env python3
"""REMOVE WHEN: the bindings A/B study (README.md here) is finished and its tables are in the guide.
gen_tables.py [AB_DIR] [OUT_DIR]: turn the ab/<pair>/ directories (run_ab.sh output: arms.txt, fig-*.jsonl, ab.txt) into Markdown tables, one file per comparison
in tables/ (ingest.md -> guide/import.md and guide/performance.md; materialize.md -> guide/core/queries.md and performance.md; udf.md and callbacks.md ->
performance.md and guide/core/database.md) plus tables/all.md. No number is typed here: every cell is a median, a ratio, an interval or a count read from the
rounds and from ab.py's own output. The medians are over the CLEAN pairs only (round 0, the rounds ab.py dropped for noise, throttle or a temperature gap, and
rounds missing an arm are left out), so they are the rounds the ratio comes from. The ratio is ab.py's: the median of the per-round ratios B/A with its
bootstrap 95% interval, so below 1.00 means B is better. Run `gen_tables.py` again after any top-up."""
import glob, json, os, re, statistics, sys

H = os.path.dirname(os.path.abspath(__file__))
AB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, "ab")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(H, "tables")
FIGS = {"ingest": [("total", "total time"), ("rows_per_s", "throughput"), ("rss_delta", "peak RSS delta")],
        "materialize": [("seconds", "time"), ("rss_delta", "peak RSS delta")],
        "udf": [("seconds", "time"), ("per_row_us", "cost per row")],
        "callbacks": [("seconds", "time"), ("per_record_us", "cost per record")],
        "loadpath": [("total", "total time (load, plus the index build for idx_*_after)"), ("rows_per_s", "throughput"), ("rss_delta", "peak RSS delta"), ("build_s", "index build time"), ("rows_lost", "rows lost")],
        "vectors": [("total", "time to the first answer (load + rebuild + first search)"), ("load_s", "load"), ("rebuild_s", "rebuild"), ("first_search_s", "first search"), ("recall_at_10", "recall at 10"), ("rss_delta", "peak RSS delta")]}
DOCS = {"ingest": "guide/import.md (Bulk Ingest Recommendation) and guide/performance.md", "materialize": "guide/core/queries.md (Performance and Materialization) and guide/performance.md",
        "udf": "guide/performance.md and guide/core/database.md", "callbacks": "guide/performance.md and guide/core/database.md",
        "loadpath": "guide/import.md (parallel, buckets, commitEvery, index before or after) and guide/core/transactions.md", "vectors": "guide/vectors.md (mutations_before_rebuild)"}
UNITS = {"total": "s", "seconds": "s", "rows_per_s": "rows/s", "rss_delta": "MB", "per_row_us": "us", "per_record_us": "us", "build_s": "s", "rows_lost": "rows", "load_s": "s", "rebuild_s": "s", "first_search_s": "s", "recall_at_10": "fraction"}


def num(x):
    if x is None: return "n/a"
    if abs(x) >= 1000: return f"{x:,.0f}"
    return f"{x:.3g}"


def parse_args(s):
    t = s.split(); d = {}
    for i, w in enumerate(t):
        if w.startswith("--") and i + 1 < len(t): d[w[2:]] = t[i + 1]
    return d


def sections(path):
    secs, cur = {}, None
    for line in open(path, errors="replace"):
        if line.startswith("== "): cur = line[3:].strip(); secs[cur] = []
        elif cur: secs[cur].append(line.rstrip("\n"))
    return secs


def analyse(lines):
    excl, ratio, ci, verdict, clean = set(), None, None, "", None
    for l in lines:
        if m := re.match(r"noise: dropped round (\d+)", l): excl.add(int(m.group(1)))
        if m := re.match(r"clean pairs (\d+), dropped (\d+) ?(\[.*\])?", l):
            clean = int(m.group(1))
            if m.group(3): excl |= {int(x) for x in re.findall(r"\d+", m.group(3))}
        if m := re.match(r"median ratio B vs A (\S+)\s+95% CI \[(\S+), (\S+)\]", l): ratio, ci = float(m.group(1)), (float(m.group(2)), float(m.group(3)))
        if l.startswith("VERDICT"): verdict = l[len("VERDICT: "):]
    return excl, ratio, ci, verdict, clean


def pair_values(path, excl):
    by = {}
    for l in open(path):
        r = json.loads(l)
        if r["round"] == 0 or r["round"] in excl: continue
        by.setdefault(r["round"], {})[r["arm"]] = r["value"]
    return [(p["A"], p["B"]) for k, p in sorted(by.items()) if "A" in p and "B" in p]


def verdict_cell(verdict):
    return {"": "no data"}.get(verdict, verdict)


def main():
    os.makedirs(OUT, exist_ok=True); per = {}
    for d in sorted(glob.glob(AB + "/*/")):
        if not os.path.exists(d + "arms.txt") or not os.path.exists(d + "ab.txt"): continue
        meta = dict(l.rstrip("\n").split(" ", 1) for l in open(d + "arms.txt") if " " in l)
        per.setdefault(meta["comparison"], []).append((d, meta, parse_args(meta["args"]), sections(d + "ab.txt")))
    allmd = []
    for cmp_, items in per.items():
        figs = FIGS[cmp_]; md = [f"# {cmp_}: tables for {DOCS[cmp_]}", "",
            "Laptop, program pinned to cores 6-7, one fresh process per run, arms interleaved A,B / B,A with a 65 C start gate, round 0 dropped, runs overlapping a noisy "
            "interval dropped (tools/ab.py --noise). Median of the clean pairs for each arm; B / A is the median of the per-round ratios with its bootstrap 95% interval "
            "(below 1.00 = B is better; the interval, not the point, is the claim).", ""]
        for fig, label in figs:
            rows = []
            for d, meta, a, secs in items:
                key = f"fig-{fig}"; path = f"{d}fig-{fig}.jsonl"
                if key not in secs or not os.path.exists(path): continue
                excl, ratio, ci, verdict, clean = analyse(secs[key]); pv = pair_values(path, excl)
                if not pv: continue
                ma, mb = statistics.median(x for x, _ in pv), statistics.median(y for _, y in pv)
                size = a.get("rows", "?"); shape = a.get("shape", a.get("mode", a.get("via", (a["dim"] + " dims") if "dim" in a else (("workers " + a["workers"]) if "workers" in a else ""))))
                extra = a.get("via", "") if cmp_ == "callbacks" else ""
                row = {"size": int(size) if size.isdigit() else 0, "shape": f"{shape}" + (f", {a['mode']}" if cmp_ == "udf" and "mode" in a and "shape" in a else ""), "A": meta["A"], "B": meta["B"],
                       "ma": ma, "mb": mb, "ratio": ratio, "ci": ci, "verdict": verdict, "n": len(pv), "clean": clean}
                if cmp_ in ("udf", "callbacks") and fig == "seconds" and size.isdigit():  # per-row cost of B over A, per clean pair
                    row["delta"] = statistics.median((y - x) / int(size) * 1e6 for x, y in pv)
                rows.append(row)
            if not rows: continue
            u = UNITS[fig]; head = "| Rows | Case | A | B | A median | B median | B / A (95% interval) | Verdict | Clean pairs |"
            if any("delta" in r for r in rows): head = head + " B minus A per row (us) |"
            md += [f"## {label} ({u})", "", head, "|" + "---|" * (head.count("|") - 1)]
            for r in sorted(rows, key=lambda r: (r["shape"], r["size"], r["A"], r["B"])):
                rat = "n/a" if r["ratio"] is None else f"{r['ratio']:.2f} ({r['ci'][0]:.2f} to {r['ci'][1]:.2f})"
                line = f"| {r['size']:,} | {r['shape']} | {r['A']} | {r['B']} | {num(r['ma'])} | {num(r['mb'])} | {rat} | {verdict_cell(r['verdict'])} | {r['n']} |"
                if any("delta" in x for x in rows): line = line + f" {num(r.get('delta'))} |"
                md.append(line)
            md.append("")
        open(f"{OUT}/{cmp_}.md", "w").write("\n".join(md)); allmd += md + [""]
        print(f"wrote {OUT}/{cmp_}.md")
    open(f"{OUT}/all.md", "w").write("\n".join(allmd))


if __name__ == "__main__":
    main()

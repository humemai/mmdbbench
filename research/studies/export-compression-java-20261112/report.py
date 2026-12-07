#!/usr/bin/env python3
"""report.py [--write] [--check [--smoke]]   (run as: uv run --no-project --python 3.12 python -I report.py ...)

Reads results/nN-jdkJ.jsonl (one JSON object per line, written by src/ExportCompressionRepro.java) and prints the tables of the study as Markdown.
  --write           also write results/tables.md (the four full tables; build_draft.py puts them into a collapsed block of ISSUE-FINAL.md) and
                    results/compact.json + results/compact.md (the compact table and every derived figure the final text quotes)
  --check           the gate: every expected cell exists, every row is ok, every output decompresses to the plain bytes, the engine's importer read every
                    distinct file back with the same counts, the shell checks passed; exit 1 and one line per problem otherwise
  --check --smoke   the same for the N = 2,000 smoke cells (and MinimalRepro's smoke output)
Without --smoke only the real cells (N = 20,000 and 100,000) are read; the smoke cells (N = 2,000) are never in a table.
Numbers are computed here from the rows, never typed. A projected export wall is stock median - gzip-default median + arm median (all compress-only
medians read the same plain file, so the read cost cancels): a projection, not a measurement of a patched engine (README rule J5)."""
import json
import os
import re
import statistics as st
import sys

H = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(H, "results")
MAIN_ARMS = ["read-only", "none", "gzip-default", "gzip-level6", "gzip-level1", "par4-level6", "par4-level1"]
AUX_ARM = "gzip-default-buf64k"
REAL_CELLS = [(20000, 25), (20000, 21), (100000, 25), (100000, 21)]
SMOKE_CELLS = [(2000, 25), (2000, 21)]
MINIMAL_MODES = ["engine export, gzip default", "gzip-6", "gzip-1", "gzip-6-4-threads", "none"]


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def cell_path(n, jv):
    return os.path.join(RES, "n%d-jdk%d.jsonl" % (n, jv))


def timed(rows, phase, variant):
    return [r["wall_s"] for r in rows if r.get("phase") == phase and r.get("variant") == variant and not r.get("warmup")]


def med(xs):
    return st.median(xs) if xs else None


def last_bytes(rows, phase, variant):
    xs = [r["bytes"] for r in rows if r.get("phase") == phase and r.get("variant") == variant]
    return xs[-1] if xs else None


def summarize(rows):
    s = {"env": next((r for r in rows if r.get("phase") == "env"), {})}
    s["stock"] = timed(rows, "export", "stock")
    s["stock_bytes"] = last_bytes(rows, "export", "stock")
    s["plain"] = next((r for r in rows if r.get("phase") == "plain"), {})
    arms = [a for a in MAIN_ARMS + [AUX_ARM] if timed(rows, "compress", a)]
    s["arms"] = {a: {"walls": timed(rows, "compress", a), "bytes": last_bytes(rows, "compress", a)} for a in arms}
    s["verify"] = {r["variant"]: r for r in rows if r.get("phase") == "verify"}
    s["import"] = {r["variant"]: r for r in rows if r.get("phase") == "import"}
    s["gen"] = next((r for r in rows if r.get("phase") == "gen"), {})
    return s


def fmt(x, nd=2):
    return "-" if x is None else ("%." + str(nd) + "f") % x


def rng(xs):
    return "%s to %s" % (fmt(min(xs)), fmt(max(xs))) if xs else "-"


def cell_table(n, jv, rows):
    s = summarize(rows)
    env = s["env"]
    stock_med = med(s["stock"])
    d = s["arms"].get("gzip-default")
    d_med = med(d["walls"]) if d else None
    d_bytes = d["bytes"] if d else None
    out = []
    out.append("#### JDK %s, N = %s vertices (%s edges)" % (env.get("java_version", "?"), format(n, ","), format(n * 5, ",")))
    out.append("")
    out.append("Cores allowed %s, heap %s MiB, engine %s build %s. Plain JSONL %s bytes (%s lines). Engine export (`new Exporter(db, file)`, stock): median %s s, range %s s over %d timed runs, file %s bytes." % (
        env.get("cpus_allowed", "?"), env.get("max_heap_mib", "?"), env.get("engine_version", "?"), str(env.get("engine_build", "?"))[:10],
        format(s["plain"].get("bytes", 0), ","), format(int(s["plain"].get("lines", 0)), ","), fmt(stock_med), rng(s["stock"]), len(s["stock"]),
        format(s["stock_bytes"] or 0, ",")))
    out.append("")
    out.append("| arm | compress-only wall, s (median) | range, s | vs gzip default | file bytes | file size vs default | projected export wall, s | projected saving |")
    out.append("|---|---|---|---|---|---|---|---|")
    for a in MAIN_ARMS + [AUX_ARM]:
        if a not in s["arms"]:
            continue
        w = s["arms"][a]["walls"]
        m = med(w)
        b = s["arms"][a]["bytes"]
        speed = "%.2fx" % (d_med / m) if d_med and m else "-"
        size = "%.3f" % (b / d_bytes) if (b and b > 0 and d_bytes) else "-"
        if a == "read-only" or stock_med is None or d_med is None:
            proj, save = "-", "-"
        else:
            p = stock_med - d_med + m
            proj, save = fmt(p), "%.1f%%" % (100.0 * (stock_med - p) / stock_med)
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (a, fmt(m), rng(w), speed, format(b, ",") if b and b > 0 else "-", size, proj, save))
    out.append("")
    if d_med and stock_med:
        out.append("Share of the stock export that the gzip-default stage takes, projected (gzip-default compress-only median / stock export median): %.1f%%." % (100.0 * d_med / stock_med))
        out.append("")
    ok_v = [a for a, r in s["verify"].items() if r.get("content_equals_plain")]
    bad_v = [a for a, r in s["verify"].items() if not r.get("content_equals_plain")]
    ok_i = [a for a, r in s["import"].items() if r.get("ok")]
    bad_i = [a for a, r in s["import"].items() if not r.get("ok")]
    eq = s["verify"].get("gzip-default", {}).get("file_equals_stock")
    out.append("Output check: %d of %d output files decompress to the plain bytes (failed: %s); the engine's importer read back %d of %d (failed: %s); gzip-default output equals the stock export file byte for byte: %s." % (
        len(ok_v), len(s["verify"]), ", ".join(bad_v) or "none", len(ok_i), len(s["import"]), ", ".join(bad_i) or "none", eq))
    out.append("")
    return "\n".join(out)


COMPACT_ARMS = [("gzip-default", "gzip, default level (what the exporter does today)"), ("gzip-level1", "gzip, level 1"),
                ("par4-level6", "4 threads, level 6"), ("par4-level1", "4 threads, level 1"), ("none", "no compression (plain copy)")]
HEADLINE_N = 100000
SMALL_N = 20000
JDKS = [25, 21]


def cell_figures(rows):
    """Every figure of one cell, computed from the rows (nothing typed). saving = 100 * (gzip-default median - arm median) / stock median, which is the
    projected saving of cell_table (projected wall = stock - gzip-default + arm)."""
    s = summarize(rows)
    stock = med(s["stock"])
    d = s["arms"]["gzip-default"]
    dm, db = med(d["walls"]), d["bytes"]
    arms = {}
    for a, v in s["arms"].items():
        m = med(v["walls"])
        b = v["bytes"]
        arms[a] = {"wall": m, "bytes": b, "size": (b / db) if b and b > 0 else None,
                   "saving": None if a == "read-only" else 100.0 * (dm - m) / stock}
    return {"jdk": s["env"].get("java_version"), "stock": stock, "stock_runs": len(s["stock"]), "reps": int(s["env"].get("reps", 0)),
            "cores": s["env"].get("cpus_allowed"), "block_mib": s["env"].get("block_bytes", 0) / 1048576.0, "share": 100.0 * dm / stock,
            "plain_bytes": s["plain"].get("bytes"), "default_bytes": db, "arms": arms, "edges_per_vertex": s["gen"].get("links", 0) / max(1, s["gen"].get("items", 1)),
            "verify_ok": len([1 for r in s["verify"].values() if r.get("content_equals_plain")]), "verify_n": len(s["verify"]),
            "import_ok": len([1 for r in s["import"].values() if r.get("ok")]), "import_n": len(s["import"]),
            "default_equals_stock": bool(s["verify"].get("gzip-default", {}).get("file_equals_stock"))}


def vector_dim():
    """The vector dimension of the reproducer (src/MinimalRepro.java: new float[N])."""
    m = re.search(r"new float\[(\d+)\]", open(os.path.join(H, "src", "MinimalRepro.java")).read())
    return int(m.group(1))


def compact(cells):
    """cells: {(n, jdk): rows}. Returns the dict that results/compact.json holds and build_draft.py reads."""
    fig = {(n, jv): cell_figures(rows) for (n, jv), rows in cells.items()}
    big = [fig[(HEADLINE_N, jv)] for jv in JDKS]
    small = [fig[(SMALL_N, jv)] for jv in JDKS]
    allc = big + small

    def rng_of(vals, nd=1):
        lo, hi = min(vals), max(vals)
        return {"lo": "%.*f" % (nd, lo), "hi": "%.*f" % (nd, hi), "lo0": "%.0f" % lo, "hi0": "%.0f" % hi}

    out = {"n_big": format(HEADLINE_N, ","), "n_small": format(SMALL_N, ","), "jdk_versions": [c["jdk"] for c in big], "dim": vector_dim(),
           "edges_per_vertex": "%.0f" % big[0]["edges_per_vertex"], "reps": big[0]["reps"], "cores": big[0]["cores"], "block_mib": "%.0f" % big[0]["block_mib"],
           "stock_runs": big[0]["stock_runs"], "stock": ["%.2f" % c["stock"] for c in big], "plain_bytes": format(big[0]["plain_bytes"], ","),
           "default_bytes": [format(c["default_bytes"], ",") for c in big], "share_all": rng_of([c["share"] for c in allc]),
           "share_big": rng_of([c["share"] for c in big]), "share_small": rng_of([c["share"] for c in small]),
           "share_median_round10": int(round(st.median([c["share"] for c in allc]) / 10.0)) * 10,
           "verify_ok": sum(c["verify_ok"] for c in allc), "verify_n": sum(c["verify_n"] for c in allc),
           "import_ok": sum(c["import_ok"] for c in allc), "import_n": sum(c["import_n"] for c in allc),
           "default_equals_stock": all(c["default_equals_stock"] for c in allc), "arms": {}}
    for a, _ in COMPACT_ARMS:
        row = {"wall": ["%.2f" % c["arms"][a]["wall"] for c in big], "size": ["%.3f" % c["arms"][a]["size"] for c in big],
               "bytes": [format(c["arms"][a]["bytes"], ",") for c in big]}
        if a != "gzip-default":
            row["saving"] = ["%.1f" % c["arms"][a]["saving"] for c in big]
            row["saving_all"] = rng_of([c["arms"][a]["saving"] for c in allc])
            row["saving_big"] = rng_of([c["arms"][a]["saving"] for c in big])
            row["saving_small"] = rng_of([c["arms"][a]["saving"] for c in small])
            row["size_more_pct"] = "%.1f" % (100.0 * (big[0]["arms"][a]["size"] - 1.0))
            row["size_same_on_jdks"] = row["size"][0] == row["size"][1]
        out["arms"][a] = row
    return out


def compact_md(c):
    out = ["Compact table, generated by report.py --write from results/*.jsonl (N = %s; the same figures are in compact.json)." % c["n_big"], ""]
    out.append("Stock export call at N = %s (median of %d timed runs after 1 warm-up): %s s on JDK %s and %s s on JDK %s." % (
        c["n_big"], c["stock_runs"], c["stock"][0], c["jdk_versions"][0], c["stock"][1], c["jdk_versions"][1]))
    out.append("")
    out.append("| arm | compress-only s, JDK %s | compress-only s, JDK %s | file size vs default | projected export saving, JDK %s | projected export saving, JDK %s |" % (
        c["jdk_versions"][0], c["jdk_versions"][1], c["jdk_versions"][0], c["jdk_versions"][1]))
    out.append("|---|---|---|---|---|---|")
    for a, label in COMPACT_ARMS:
        r = c["arms"][a]
        size = r["size"][0] if r["size"][0] == r["size"][1] else "%s / %s" % tuple(r["size"])
        sav = ["-", "-"] if a == "gzip-default" else ["%s%%" % x for x in r["saving"]]
        out.append("| %s | %s | %s | %s | %s | %s |" % (label, r["wall"][0], r["wall"][1], size, sav[0], sav[1]))
    out.append("")
    out.append("Derived figures: gzip-default share of the stock export, all four cells %s to %s percent (rounded %s to %s); " % (
        c["share_all"]["lo"], c["share_all"]["hi"], c["share_all"]["lo0"], c["share_all"]["hi0"]) +
        "N = %s only %s to %s percent." % (c["n_small"], c["share_small"]["lo"], c["share_small"]["hi"]))
    for a, _ in COMPACT_ARMS[1:]:
        r = c["arms"][a]
        out.append("%s: projected saving, all four cells %s to %s percent (rounded %s to %s); N = %s only %s to %s percent; file %s percent larger than the default file (ratio %s)." % (
            a, r["saving_all"]["lo"], r["saving_all"]["hi"], r["saving_all"]["lo0"], r["saving_all"]["hi0"], c["n_small"], r["saving_small"]["lo"], r["saving_small"]["hi"],
            r["size_more_pct"], r["size"][0]))
    out.append("")
    out.append("Run parameters: vector dimension %s, %s edges per vertex, cores %s, %d timed runs per arm, %s MiB blocks in the parallel arms, plain JSONL %s bytes at N = %s, gzip-default file %s bytes (JDK %s) and %s bytes (JDK %s)." % (
        c["dim"], c["edges_per_vertex"], c["cores"], c["reps"], c["block_mib"], c["plain_bytes"], c["n_big"], c["default_bytes"][0], c["jdk_versions"][0],
        c["default_bytes"][1], c["jdk_versions"][1]))
    out.append("Output checks over the four cells: %d of %d output files decompress to the plain bytes; the engine's importer read back %d of %d; gzip-default output equals the stock export file byte for byte in all four cells: %s." % (
        c["verify_ok"], c["verify_n"], c["import_ok"], c["import_n"], c["default_equals_stock"]))
    out.append("")
    return "\n".join(out)


def check(smoke):
    cells = SMOKE_CELLS if smoke else REAL_CELLS
    problems, warns = [], []
    for n, jv in cells:
        p = cell_path(n, jv)
        tag = "n=%d jdk=%d" % (n, jv)
        if not os.path.exists(p):
            problems.append("%s: no result file %s" % (tag, p))
            continue
        rows = load(p)
        s = summarize(rows)
        env = s["env"]
        if not str(env.get("java_version", "")).startswith(str(jv) + "."):
            problems.append("%s: java_version %s" % (tag, env.get("java_version")))
        if "a3a5d12457" not in str(env.get("engine_build", "")):
            problems.append("%s: engine build %s" % (tag, env.get("engine_build")))
        if not any(r.get("phase") == "done" and r.get("ok") for r in rows):
            problems.append("%s: no done row (the run did not finish)" % tag)
        reps = int(env.get("reps", 0))
        exports = [r for r in rows if r.get("phase") == "export" and r.get("variant") == "stock"]
        if len(exports) != reps + 1 or any(r.get("bytes", 0) <= 0 for r in exports):
            problems.append("%s: %d stock export rows, expected %d with bytes > 0" % (tag, len(exports), reps + 1))
        if not s["plain"] or s["plain"].get("bytes", 0) <= 0 or int(s["plain"].get("lines", 0)) <= 0:
            problems.append("%s: no plain row" % tag)
        arms = MAIN_ARMS + ([AUX_ARM] if n == 20000 else [])
        for a in arms:
            k = len([r for r in rows if r.get("phase") == "compress" and r.get("variant") == a])
            if k != reps + 1:
                problems.append("%s: arm %s has %d rows, expected %d" % (tag, a, k, reps + 1))
        for a in arms:
            if a == "read-only":
                continue
            v = s["verify"].get(a)
            if not v or not v.get("content_equals_plain"):
                problems.append("%s: arm %s output does not decompress to the plain bytes (%s)" % (tag, a, v))
            i = s["import"].get(a)
            if not i or not i.get("ok"):
                problems.append("%s: arm %s import check failed (%s)" % (tag, a, i))
        gd = s["verify"].get("gzip-default")
        if gd and not gd.get("file_equals_stock"):
            warns.append("%s: gzip-default output is NOT byte-identical to the stock export file (README rule J2: the projection holds only for equal bytes)" % tag)
        sv = os.path.join(RES, "n%d-jdk%d.shell-verify.txt" % (n, jv))
        if not os.path.exists(sv):
            problems.append("%s: no shell-verify file" % tag)
        else:
            lines = [ln for ln in open(sv).read().splitlines() if ln.strip()]
            nok = len([ln for ln in lines if ln.startswith("OK ")])
            if any(ln.startswith("FAIL") for ln in lines) or nok != len([a for a in arms if a != "read-only"]):
                problems.append("%s: shell-verify has %d OK lines and failures: %s" % (tag, nok, [ln for ln in lines if ln.startswith("FAIL")]))
        mn = os.path.join(RES, "minimal-n%d-jdk%d.txt" % (n, jv))
        if smoke or n == 20000:
            if not os.path.exists(mn):
                problems.append("%s: no MinimalRepro output %s" % (tag, mn))
            else:
                txt = open(mn).read()
                for mode in MINIMAL_MODES:
                    if not re.search(r"^%s:?\s+\d+[.,]\d+ s\s+\S+ bytes" % re.escape(mode), txt, re.M):
                        problems.append("%s: MinimalRepro output has no line for '%s'" % (tag, mode))
    for w in warns:
        print("WARN " + w)
    for p in problems:
        print("PROBLEM " + p)
    print("report.py --check%s: %d problem(s), %d warning(s)" % (" --smoke" if smoke else "", len(problems), len(warns)))
    return 1 if problems else 0


def main():
    args = sys.argv[1:]
    smoke = "--smoke" in args
    if "--check" in args:
        sys.exit(check(smoke))
    parts = ["Generated by report.py from results/*.jsonl. A projected export wall is stock median - gzip-default median + arm median (a projection, not a patched-engine run).", ""]
    for n, jv in (SMOKE_CELLS if smoke else REAL_CELLS):
        p = cell_path(n, jv)
        if os.path.exists(p):
            parts.append(cell_table(n, jv, load(p)))
    text = "\n".join(parts)
    print(text)
    if "--write" in args and not smoke:
        with open(os.path.join(RES, "tables.md"), "w") as f:
            f.write(text + "\n")
        cells = {(n, jv): load(cell_path(n, jv)) for n, jv in REAL_CELLS}
        c = compact(cells)
        with open(os.path.join(RES, "compact.json"), "w") as f:
            json.dump(c, f, indent=1, sort_keys=True)
            f.write("\n")
        with open(os.path.join(RES, "compact.md"), "w") as f:
            f.write(compact_md(c))


if __name__ == "__main__":
    main()

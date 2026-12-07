"""summarize.py OUT [OUT ...] : Markdown tables for the results comment on ArcadeData/arcadedb-python#369, generated from OUT/rows.jsonl and the output of score.py.

Written 2026-11-12 after the 10,000 and 100,000 vertex runs (the rules were fixed in score.py before; nothing here changes a rule). Stdlib only.
It runs score.py (same folder) on the OUT directories of each size, so the exactness lines are the scorer's own, and it reads rows.jsonl for the figures.
Usage: uv run --no-project --python 3.12 python -I summarize.py out-native-10000 out-jvm-10000 out-native-100000 out-jvm-100000 > tables.md
       with --json FILE it also writes every number it printed (for the prose) to FILE; --variants fin,mix (default) picks the rows of the tables; --skip-exactness leaves the exactness section out.
"""
import json
import os
import statistics
import subprocess
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SHAPES = ["doc", "graph", "vec"]
VARIANTS = ["fin", "mix"]


def load_rows(outs):
    rows = []
    for o in outs:
        with open(os.path.join(o, "rows.jsonl")) as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
    return rows


def key_of(r):
    ph = r["phase"]
    if ph == "export":
        return "export:" + r["api"]
    if ph == "digest":
        return "digest:" + r["which"]
    if ph == "mutate":
        return "mutate:" + r["kind"]
    return ph


def group(rows):
    g = defaultdict(list)
    for r in rows:
        if r["phase"] in ("probe", "expect"):
            continue
        g[(r["wheel"], r["size"], r["shape"], r["variant"], key_of(r))].append(r)
    return g


def vals(g, wheel, size, shape, variant, key, field):
    rs = g.get((wheel, size, shape, variant, key), [])
    return [r[field] for r in rs if r.get("ok") and r.get(field) is not None]


def spread(xs, nd=2):
    """'median (min to max)' of a list, or 'n/a'."""
    if not xs:
        return "n/a"
    return "%.*f (%.*f to %.*f)" % (nd, statistics.median(xs), nd, min(xs), nd, max(xs))


def mib(xs):
    return spread(xs, 0)


def num(n):
    return "{:,}".format(int(n))


def run_score(outs):
    p = subprocess.run([sys.executable, "-I", os.path.join(HERE, "score.py")] + outs, capture_output=True, text=True)
    return p.stdout.splitlines()


def main():
    args = [a for a in sys.argv[1:]]
    jpath = None
    if "--json" in args:
        i = args.index("--json")
        jpath = args[i + 1]
        del args[i:i + 2]
    global VARIANTS
    skip_ex = "--skip-exactness" in args
    if skip_ex:
        args.remove("--skip-exactness")
    if "--variants" in args:
        i = args.index("--variants")
        VARIANTS = args[i + 1].split(",")
        del args[i:i + 2]
    outs = args
    rows = load_rows(outs)
    g = group(rows)
    sizes = sorted({r["size"] for r in rows if r["size"] > 0})
    facts = {"sizes": sizes, "n": {}}
    out = []
    P = out.append

    # reps actually present per (wheel, size, cell) for the timed phases
    short = {}
    for (w, s, sh, v, k), rs in g.items():
        if k in ("export:sql", "import", "gen"):
            short.setdefault((w, s, sh, v, k), len([r for r in rs if r.get("ok")]))
    ns = sorted(set(short.values()))
    facts["n"]["timed_reps_per_cell"] = ns
    P("<!-- timed rows per (wheel, size, cell, phase): %s -->" % ns)

    # 1. time
    P("TABLE time")
    P("| vertices | cell | records | export native | export JVM | import native | import JVM |")
    P("|---:|---|---:|---:|---:|---:|---:|")
    for s in sizes:
        for sh in SHAPES:
            for v in VARIANTS:
                rec = vals(g, "native", s, sh, v, "export:sql", "records")
                cells = []
                for ph in ("export:sql", "import"):
                    for w in ("native", "jvm"):
                        cells.append(spread(vals(g, w, s, sh, v, ph, "wall_s"), 2))
                P("| %s | %s:%s | %s | %s |" % (num(s), sh, v, num(statistics.median(rec)) if rec else "n/a", " | ".join(cells)))
    P("")

    # 1b. per million records, medians, and the load / backup comparison
    P("TABLE permillion")
    P("| vertices | cell | export s per M records native | export JVM | import native | import JVM | load (`gen`) s native | load JVM | backup s native | backup JVM |")
    P("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in sizes:
        for sh in SHAPES:
            for v in VARIANTS:
                rec = statistics.median(vals(g, "native", s, sh, v, "export:sql", "records") or [0])
                cs = []
                for ph in ("export:sql", "import"):
                    for w in ("native", "jvm"):
                        x = vals(g, w, s, sh, v, ph, "wall_s")
                        cs.append("%.1f" % (statistics.median(x) / rec * 1e6) if x and rec else "n/a")
                for ph in ("gen", "backup"):
                    for w in ("native", "jvm"):
                        x = vals(g, w, s, sh, v, ph, "wall_s")
                        cs.append("%.2f" % statistics.median(x) if x else "n/a")
                P("| %s | %s:%s | %s |" % (num(s), sh, v, " | ".join(cs)))
    P("")

    # 2. memory
    P("TABLE memory")
    P("| vertices | cell | export peak MiB native | export JVM | import peak MiB native | import JVM | after open native | after open JVM |")
    P("|---:|---|---:|---:|---:|---:|---:|---:|")
    for s in sizes:
        for sh in SHAPES:
            for v in VARIANTS:
                cs = []
                for ph in ("export:sql", "import"):
                    for w in ("native", "jvm"):
                        cs.append(mib(vals(g, w, s, sh, v, ph, "hwm_mib")))
                for w in ("native", "jvm"):
                    cs.append(mib(vals(g, w, s, sh, v, "export:sql", "hwm_open_mib") + vals(g, w, s, sh, v, "import", "hwm_open_mib")))
                P("| %s | %s:%s | %s |" % (num(s), sh, v, " | ".join(cs)))
    P("")

    # 3. sizes
    P("TABLE sizes")
    P("| vertices | cell | export file MB native | export file MB JVM | plain JSONL MB native | plain JSONL MB JVM | plain / file native | plain / file JVM | backup zip MB native | backup zip MB JVM |")
    P("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in sizes:
        for sh in SHAPES:
            for v in VARIANTS:
                cs = []
                ratios = []
                for fld in ("file_bytes", "plain_bytes"):
                    for w in ("native", "jvm"):
                        x = vals(g, w, s, sh, v, "export:sql", fld)
                        cs.append("%.2f" % (statistics.median(x) / 1e6) if x else "n/a")
                for w in ("native", "jvm"):
                    f_ = vals(g, w, s, sh, v, "export:sql", "file_bytes")
                    p_ = vals(g, w, s, sh, v, "export:sql", "plain_bytes")
                    ratios.append("%.2f" % (statistics.median(p_) / statistics.median(f_)) if f_ and p_ else "n/a")
                bk = []
                for w in ("native", "jvm"):
                    x = vals(g, w, s, sh, v, "backup", "file_bytes")
                    bk.append("%.2f" % (statistics.median(x) / 1e6) if x else "n/a")
                P("| %s | %s:%s | %s |" % (num(s), sh, v, " | ".join(cs + ratios + bk)))
    P("")

    # 4. exactness, from the scorer's own lines (one scorer run per size, both wheels)
    by_size = defaultdict(list)
    for o in outs:
        sz = int(o.rstrip("/").rsplit("-", 1)[1])
        by_size[sz].append(o)
    ex_start = len(out)
    P("TABLE exactness")
    P("| vertices | wheel | R1 to R3 import = source | R3 schema | R5 source = generator | R6 restore = source | R7 controls (prop, cnt) | R16 probe |")
    P("|---:|---|---:|---:|---:|---:|---|---:|")
    verdicts = {}
    fails = []
    for s in sizes:
        lines = run_score(by_size[s])
        verdicts[s] = [x for x in lines if x.startswith("VERDICT")][0]
        for x in lines:
            if x.startswith(("FAIL", "INVALID", "INCOMPLETE")):
                fails.append((s, x))
        cnt = defaultdict(lambda: [0, 0])  # (wheel, rule-label) -> [pass, total]
        for x in lines:
            parts = x.split(" ", 3)
            if len(parts) < 4 or parts[0] not in ("PASS", "FAIL"):
                continue
            kind, rule, cell, text = parts
            w = cell.split("/")[0]
            lab = rule
            if rule == "R7":
                lab = "R7 prop" if "'prop'" in text else "R7 cnt"
            cnt[(w, lab)][1] += 1
            if kind == "PASS":
                cnt[(w, lab)][0] += 1
        for w in ("native", "jvm"):
            def pt(lab):
                p_, t_ = cnt[(w, lab)]
                return "%d of %d" % (p_, t_)
            P("| %s | %s | %s | %s | %s | %s | prop %s, cnt %s | %s |" % (num(s), w, pt("R1-R3"), pt("R3"), pt("R5"), pt("R6"), pt("R7 prop"), pt("R7 cnt"), pt("R16")))
    P("")
    P("VERDICTS")
    for s in sizes:
        P("- %s vertices: `%s`" % (num(s), verdicts[s].split(": ", 1)[1]))
    P("")
    P("NOT PASSING")
    for s, x in fails:
        P("- %s: %s" % (num(s), x[:260]))
    if skip_ex:
        del out[ex_start:]

    # facts for the prose
    for s in sizes:
        for w in ("native", "jvm"):
            for ph in ("export:sql", "import", "gen", "backup"):
                for sh in SHAPES:
                    for v in VARIANTS:
                        x = vals(g, w, s, sh, v, ph, "wall_s")
                        h = vals(g, w, s, sh, v, ph, "hwm_mib")
                        facts["%s/%d/%s/%s/%s" % (w, s, sh, v, ph)] = {"median": statistics.median(x) if x else None, "min": min(x) if x else None, "max": max(x) if x else None, "n": len(x), "hwm_median": statistics.median(h) if h else None, "hwm_max": max(h) if h else None}
    sys.stdout.write("\n".join(out) + "\n")
    if jpath:
        with open(jpath, "w") as fh:
            json.dump(facts, fh, indent=1, sort_keys=True)


main()

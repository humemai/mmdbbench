#!/usr/bin/env python3
"""Analysis of coordinator output. Per operation: per route the median over repetitions of the per-run p50 (and p99, client CPU per call,
server CPU per call), the ratio of medians against a baseline route with a bootstrap 95% interval (10,000 resamples of both arms) and the
two-sided Mann-Whitney U p, and the verdict under the repetition rule (HUNT-PLAN.md): a ratio under 1.3x either way is not called a
difference; a difference needs |ratio| >= 1.3, an interval that excludes 1, and p < 0.05. Also: the identical-answers table and the
read-back checks. usage: analyze.py OUTDIR [BASELINE=http_lean] [--min-rep N]. ASCII only."""
import json
import random
import statistics
import sys
from collections import defaultdict

from scipy.stats import mannwhitneyu

out = sys.argv[1]
base = "http_lean"
min_rep = 1
quiet = None   # --quiet X: keep only repetitions in which EVERY arm's slot had at most X foreign cores (the 'quiet cut')
_args = sys.argv[2:]
while _args:
    a = _args.pop(0)
    if a == "--min-rep":
        min_rep = int(_args.pop(0))
    elif a == "--quiet":
        quiet = float(_args.pop(0))
    elif not a.startswith("--"):
        base = a

ROUTE_ORDER = ["raw_hc", "http_lean", "httpx_bare_abs", "httpx_bare", "off_http_branch_hct", "off_http_proto_hct", "off_http_branch", "off_http_proto", "off_http", "off_http_branch_orjson", "off_http_branch_msgspec", "off_http_orjson", "off_http_msgspec", "httpx_bare_async", "off_http_async_branch", "off_http_async", "http_requests", "http_requests", "http_lean", "pg", "bolt", "bolt_ps", "grpc", "grpc_bearer", "grpc_bearer_nogz", "off_http", "off_http_async", "off_grpc"]
recs = [json.loads(l) for l in open(out + "/runs.jsonl")]
slots = {}
for r in recs:
    if r["rep"] < min_rep:
        continue
    key = (r["route"], r["rep"])
    cur = slots.get(key)
    better = (cur is None or (r["status"] == "ok" and (cur["status"] != "ok" or (cur["dirty"] and not r["dirty"]))) or
              (cur["status"] != "ok" and r["attempt"] > cur["attempt"]))
    if better:
        slots[key] = r
runs = [s for s in slots.values() if s["status"] == "ok"]
if quiet is not None:
    by_rep = {}
    for r in runs:
        by_rep.setdefault(r["rep"], []).append(r["foreign_cores"])
    ok_reps = {rep for rep, f in by_rep.items() if max(f) <= quiet}
    runs = [r for r in runs if r["rep"] in ok_reps]
    print("# quiet cut: repetitions with every slot at most %.2f foreign cores: %s" % (quiet, sorted(ok_reps)))
routes = sorted({r["route"] for r in runs}, key=lambda x: ROUTE_ORDER.index(x) if x in
                ROUTE_ORDER else 99)
n_dirty = sum(1 for r in runs if r["dirty"])
print("# slots: %d ok runs (%d with a dirty flag kept because no clean attempt), routes: %s, reps %s" % (
    len(runs), n_dirty, ", ".join(routes), sorted({r["rep"] for r in runs})[:1] + sorted({r["rep"] for r in runs})[-1:]))

PLAN_ORDER = ["ping", "sql.noop", "cy.noop", "sql.read1", "cy.read1", "sql.update1", "cy.update1", "sql.tx1", "sql.insert1", "cy.insert1", "sql.read100", "cy.read100",
              "vec.sql", "vec.native", "ts.last", "ts.native_last", "ts.range", "ts.native_range",
              "sql.bulk", "sql.bulk_many", "sql.bulk_unary", "sql.bulk_content", "cy.bulk", "cy.bulk_unwind", "cy.bulk_graphbatch", "ts.ingest", "ts.ingest_unary"]
ops = [o for o in PLAN_ORDER if any(o in r["result"]["ops"] for r in runs)]
random.seed(7)


def vals(route, op, metric):
    return [r["result"]["ops"][op][metric] for r in runs if r["route"] == route and op in r["result"]["ops"]]


def ratio_ci(a, b):
    ra = []
    for _ in range(10000):
        ra.append(statistics.median(random.choices(b, k=len(b))) / statistics.median(random.choices(a, k=len(a))))
    ra.sort()
    return ra[250], ra[9750]


def verdict(rat, lo, hi, p):
    if rat >= 1.3 and lo > 1 and p < 0.05:
        return "slower"
    if rat <= 1 / 1.3 and hi < 1 and p < 0.05:
        return "faster"
    return "no claimed difference"


def fmt_us(x):
    return "%.0f us" % x if x < 1e4 else "%.1f ms" % (x / 1e3)


tables = {}
for op in ops:
    a = vals(base, op, "p50_us")
    lines = ["| route | n | p50 median (min-max over runs) | p99 median | client CPU/call | server CPU/call | p50 vs %s (95%% interval) | MWU p | verdict |" % base,
             "|---|---|---|---|---|---|---|---|---|"]
    for route in routes:
        b = vals(route, op, "p50_us")
        if not b:
            continue
        p99 = statistics.median(vals(route, op, "p99_us"))
        ccpu = statistics.median(vals(route, op, "client_cpu_us"))
        scpu = statistics.median(vals(route, op, "server_cpu_us"))
        if route == base or len(a) < 3 or len(b) < 3:
            rr = "(baseline)" if route == base else "n/a"
            pp = vd = ""
        else:
            rat = statistics.median(b) / statistics.median(a)
            lo, hi = ratio_ci(a, b)
            pp_ = mannwhitneyu(a, b, alternative="two-sided").pvalue
            rr = "%.2fx [%.2f, %.2f]" % (rat, lo, hi)
            pp = "%.4f" % pp_
            vd = verdict(rat, lo, hi, pp_)
        lines.append("| %s | %d | %s (%s - %s) | %s | %s | %s | %s | %s | %s |" % (
            route, len(b), fmt_us(statistics.median(b)), fmt_us(min(b)), fmt_us(max(b)), fmt_us(p99), fmt_us(ccpu), fmt_us(scpu), rr, pp, vd))
    tables[op] = "\n".join(lines)
    print("\n### %s\n" % op)
    print(tables[op])


# ---- report tables: ratios only (no absolute latency below 1 ms is quoted), absolute milliseconds only where the baseline p50 is 1 ms or more
rtables = {}
for op in ops:
    a = vals(base, op, "p50_us")
    if not a:
        continue
    abs_ok = statistics.median(a) >= 1000
    hdr = "| route | runs | p50 vs %s (95%% interval) | MWU p | verdict | p99 vs %s | client CPU share of wall | server CPU per call vs %s |%s" % (
        base, base, base, " p50 (ms) |" if abs_ok else "")
    lines = [hdr, "|---|---|---|---|---|---|---|---|" + ("---|" if abs_ok else "")]
    p99a = statistics.median(vals(base, op, "p99_us")); scpua = statistics.median(vals(base, op, "server_cpu_us"))
    for route in routes:
        b = vals(route, op, "p50_us")
        if not b:
            continue
        share = statistics.median([c / m for c, m in zip(vals(route, op, "client_cpu_us"), vals(route, op, "mean_us"))])
        p99r = statistics.median(vals(route, op, "p99_us")) / p99a
        scr = statistics.median(vals(route, op, "server_cpu_us")) / scpua
        if route == base:
            rr, pp, vd = "1.00 (baseline)", "", ""
        elif len(a) < 3 or len(b) < 3:
            rr, pp, vd = "n/a", "", ""
        else:
            rat = statistics.median(b) / statistics.median(a)
            lo, hi = ratio_ci(a, b)
            pp_ = mannwhitneyu(a, b, alternative="two-sided").pvalue
            rr, pp, vd = "%.2fx [%.2f, %.2f]" % (rat, lo, hi), "%.4f" % pp_, verdict(rat, lo, hi, pp_)
        extra = (" %.1f |" % (statistics.median(b) / 1e3)) if abs_ok else ""
        lines.append("| %s | %d | %s | %s | %s | %.2fx | %.0f%% | %.2fx |%s" % (route, len(b), rr, pp, vd, p99r, 100 * share, scr, extra))
    rtables[op] = "\n".join(lines)


# ---- split table: client CPU per call (relative to the baseline route and as a share of the wall time) and server CPU per call (relative), no absolute microseconds
split = ["| operation | route | client CPU per call vs %s | client CPU share of wall time | server CPU per call vs %s |" % (base, base), "|---|---|---|---|---|"]
for op in ("ping", "sql.noop", "cy.noop", "sql.read1", "cy.read1", "sql.update1", "sql.tx1", "sql.read100", "cy.read100", "vec.sql"):
    if not vals(base, op, "client_cpu_us"):
        continue
    cb = statistics.median(vals(base, op, "client_cpu_us")); sb = statistics.median(vals(base, op, "server_cpu_us"))
    for route in routes:
        c = vals(route, op, "client_cpu_us")
        if not c:
            continue
        share = statistics.median([x / m for x, m in zip(c, vals(route, op, "mean_us"))])
        split.append("| %s | %s | %.2fx | %.0f%% | %.2fx |" % (op, route, statistics.median(c) / cb, 100 * share, statistics.median(vals(route, op, "server_cpu_us")) / sb))
split_md = "\n".join(split)

# identical answers
GROUPS = [["sql.noop", "cy.noop"], ["vec.sql", "vec.native"], ["ts.last", "ts.native_last"], ["ts.range", "ts.native_range"]]
grouped = {o for g in GROUPS for o in g}
groups = GROUPS + [[o] for o in ops if o not in grouped]
print("\n### Identical answers (digest of the answers to a fixed probe set; every route and every spelling in a row must agree)\n")
print("| operation | routes compared | result |")
print("|---|---|---|")
for g in groups:
    d = defaultdict(set)
    for r in runs:
        for op in g:
            v = r["result"]["digests"].get(op)
            if v is not None:
                d[r["route"] + ":" + op].add(v)
    if not d:
        continue
    allv = set().union(*d.values())
    ok = len(allv) == 1
    print("| %s | %s | %s |" % (" = ".join(g), ", ".join(sorted(d)), "identical (%s)" % next(iter(allv)) if ok else "DIFFERENT: " + json.dumps({k: sorted(v) for k, v in d.items()})))
print("\n### Write and bulk read-back checks (write through the route, read back through lean HTTP)\n")
print("| operation | route | runs | all true |")
print("|---|---|---|---|")
for op in ops:
    for route in routes:
        cs = [r["result"]["checks"].get(op) for r in runs if r["route"] == route and op in r["result"]["checks"]]
        if cs:
            print("| %s | %s | %d | %s |" % (op, route, len(cs), all(cs)))

# client versus protocol split
print("\n### Client CPU versus wall (median over runs; wall = mean latency over the block)\n")
print("| operation | route | wall mean/call | client CPU/call | client CPU share of wall | server CPU/call |")
print("|---|---|---|---|---|---|")
for op in ("ping", "sql.noop", "cy.noop", "sql.read1", "cy.read1", "sql.update1", "sql.tx1", "sql.read100", "cy.read100", "vec.sql"):
    for route in routes:
        w = vals(route, op, "mean_us")
        if not w:
            continue
        c = statistics.median(vals(route, op, "client_cpu_us")); s = statistics.median(vals(route, op, "server_cpu_us")); wm = statistics.median(w)
        print("| %s | %s | %s | %s | %.0f%% | %s |" % (op, route, fmt_us(wm), fmt_us(c), 100 * c / wm, fmt_us(s)))

# conditions
print("\n### Conditions\n")
temps = [r["cond1"]["temp"] for r in runs if r["cond1"].get("temp") is not None]
av = [r["cond1"]["avail_mb"] for r in runs]
print("package temperature at run end: median %.0f C, max %.0f C; MemAvailable min %d MB; dirty-flagged slots: %d of %d; foreign CPU on the P cores: median %.3f cores, max %.3f" % (
    statistics.median(temps), max(temps), min(av), n_dirty, len(runs), statistics.median(r["foreign_cores"] for r in runs), max(r["foreign_cores"] for r in runs)))
json.dump({"routes": routes, "ops": ops, "tables": tables, "rtables": rtables, "split": split_md}, open(out + "/analysis.json", "w"))

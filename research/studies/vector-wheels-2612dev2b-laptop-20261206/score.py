#!/usr/bin/env python3
"""score.py STUDY OUTDIR: the verdicts of PREREG.md, written before any timed run. STUDY: smoke, main or big.

A round's value of a figure for an arm is that of its one fresh process. Per figure the ratio native / JVM from ab.py with its 95% interval
and the A/A control (native Z / native A). Gating figures: plan.GATE. Prints the report (markdown): the verdicts, what a user pays (absolute
medians per wheel), the recall of every arm, the price of the safe beam per wheel, the A-06 build-gap sentence, and the rows for the docs.
Writes OUTDIR/verdict.json and ab.txt. Exit 0 when every gating figure is read, else 3."""
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan  # noqa: E402
import scorelib as L  # noqa: E402
from scorelib import fmt  # noqa: E402

s = L.Study(sys.argv[1], sys.argv[2], plan.units(sys.argv[1]), plan.reps)
figures, weak_units = {}, []
print(f"# Vector build and search, native wheel against JVM wheel: {s.study}\n")
print("Ratios are native / JVM, median of the per-round ratios [95% interval]. Time and memory: below 1 native is faster or smaller. Rate "
      "(qps): above 1 native is faster. Round 0 is dropped by ab.py. gate = the figure decides.")
print("\n| unit | figure | gate | clean pairs | native / JVM [95% CI] | verdict | A/A native Z / A [95% CI] | why not read |\n|---|---|---|---|---|---|---|---|")
for unit in s.units:
    if unit in s.not_run:
        continue
    unit_bad = s.checks(unit) if not s.smoke else []
    names = [n for n in plan.GATE[unit] + plan.REPORTED if n in s.names(unit)] or list(plan.GATE[unit])
    for name in names:
        key, gating = f"{unit}/{name}", name in plan.GATE[unit] and not s.smoke
        nj = L.inverted(s.ab(unit, name, "B"))
        za = s.ab(unit, name, "Z")
        rate = name.endswith("_qps")
        words = ("native faster", "JVM faster") if not name.endswith("_mib") else ("native smaller", "JVM smaller")
        if rate:
            words = ("JVM faster", "native faster")     # a ratio below 1 means native has the lower rate
        weak, unclean, verdict = [], [], "WEAK"
        if nj is None:
            weak.append("no pairs")
        else:
            if nj["pairs"] < L.MIN_PAIRS:
                weak.append(f"{nj['pairs']} clean pairs")
            if (nj["hi"] - nj["lo"]) > L.MAX_WIDTH * nj["med"]:
                weak.append("interval wider than 0.10 x median")
            aa_pairs = za["pairs"] if za and za["med"] is not None else 0
            if aa_pairs < L.MIN_PAIRS:
                weak.append("A/A has fewer than 10 clean pairs")
            aa_clean = aa_pairs >= L.MIN_PAIRS and (za["lo"] <= 1.0 <= za["hi"] or (L.BAND[0] <= za["lo"] and za["hi"] <= L.BAND[1]))
            claim = L.direction(nj, *words)
            if nj["collision"] or (za and za["collision"]):
                verdict = "INVALID (another timed job overlapped)"
                weak.append("collision")
            elif nj["pairs"] < L.MIN_PAIRS:
                verdict = "WEAK"
            elif aa_pairs < L.MIN_PAIRS:
                verdict = "INVALID (A/A)"
            elif claim in words and not aa_clean and not (nj["hi"] < 0.90 or nj["lo"] > 1.10):
                verdict = "INVALID (A/A)"
                unclean.append("the A/A control is not clean and the interval does not lie outside [0.90, 1.10]")
            elif not weak:
                verdict = claim
            elif not gating and weak and weak == ["interval wider than 0.10 x median"] and (nj["hi"] - nj["lo"]) <= 0.25 * nj["med"]:
                verdict = claim     # reported figures (p99, qps, memory) are read with an interval up to 0.25 x median
                weak = []
            elif not gating:
                verdict = "inconclusive (wide)"
        reasons = weak + unclean
        if unit_bad:
            verdict = "INVALID (the unit's checks)"
        if gating and weak:
            weak_units.append(unit)
        if s.smoke:
            verdict = "not read (rehearsal)"
        elif not L.FINAL:
            verdict = "NOT READ (partial)"
        figures[key] = {"verdict": verdict, "gating": gating, "reasons": reasons, "native_over_jvm": nj, "aa_native": za}
        shown = L.FINAL and not s.smoke
        print(f"| {unit} | {name} | {'yes' if gating else ''} | {nj['pairs'] if nj else 0} | "
              + (f"{nj['med']:.3f} [{nj['lo']:.3f}, {nj['hi']:.3f}]" if shown and nj else "-") + f" | {verdict} | "
              + (f"{za['med']:.3f} [{za['lo']:.3f}, {za['hi']:.3f}]" if shown and za and za["med"] is not None else "-") + f" | {'; '.join(reasons) if gating else ''} |")

SHOWN = ("build_s", "vec_load_s", "fn_def_p50_ms", "fn_safe_p50_ms", "sql_def_p50_ms", "sql_safe_p50_ms", "fn_def_p99_ms", "fn_safe_p99_ms",
         "sql_def_p99_ms", "sql_safe_p99_ms", "fn_def_qps", "fn_safe_qps", "sql_def_qps", "sql_safe_qps", "peak_rss_build_mib", "peak_rss_mib")
print("\n## What a user pays: median over the rounds after 0 (absolute; seconds, milliseconds, MiB; descriptive)\n\n| unit | figure | native (A, Z) | JVM (B) |\n|---|---|---|---|")
for unit in s.units:
    for name in SHOWN:
        n, j = s.level(unit, name, "AZ"), s.level(unit, name, "B")
        if n is not None or j is not None:
            print(f"| {unit} | {name} | {fmt(n)} | {fmt(j)} |")

print("\n## Recall at k = 10 of the four modes (300 queries, exact answers by numpy; reported, never timed, never a ratio)\n\n"
      "| unit | mode | native (A, Z) | JVM (B) | native minus JVM | flagged (above 0.01) |\n|---|---|---|---|---|---|")
recall_rows = {}
for unit in s.units:
    for mode in plan.MODES:
        n, j = s.level(unit, f"recall10_{mode}", "AZ"), s.level(unit, f"recall10_{mode}", "B")
        if n is None or j is None:
            continue
        recall_rows[f"{unit}/{mode}"] = (n, j)
        print(f"| {unit} | {mode} | {n:.3f} | {j:.3f} | {n - j:+.3f} | {'yes' if abs(n - j) > 0.01 else ''} |")

print("\n## The price of the safe beam inside one wheel (safe p50 / default p50, median [min, max] over the rounds after 0), and the recall it buys\n\n"
      "| unit | wheel | call | safe / default | recall gain (safe minus default) | safe beam recommended (gain at least 0.02) |\n|---|---|---|---|---|---|")
for unit in s.units:
    for wheel, arms in (("native", "AZ"), ("JVM", "B")):
        for call, d, sf in (("find_nearest", "fn_def", "fn_safe"), ("SQL vectorNeighbors", "sql_def", "sql_safe")):
            key = "safe_cost_fn_p50" if call == "find_nearest" else "safe_cost_sql_p50"
            vals = [c["values"][key] for (u, a, k), c in s.cells.items() if u == unit and a in arms and k >= 1 and key in c["values"]]
            gain = None
            r0, r1 = s.level(unit, f"recall10_{d}", arms), s.level(unit, f"recall10_{sf}", arms)
            if r0 is not None and r1 is not None:
                gain = r1 - r0
            if vals:
                print(f"| {unit} | {wheel} | {call} | {statistics.median(vals):.2f} [{min(vals):.2f}, {max(vals):.2f}] | "
                      f"{'-' if gain is None else format(gain, '+.3f')} | {'-' if gain is None else ('yes' if gain >= 0.02 else 'no, default adequate')} |")

gap = "not read"
v = figures.get("vec128/build_s")
if v and v["native_over_jvm"] and L.FINAL and not s.smoke and not v["verdict"].startswith(("WEAK", "INVALID", "NOT READ")):
    r = v["native_over_jvm"]
    # the earlier profile (BACKLOG A-06): 12.11 s native against 7.39 s JVM wall, native 1.64 times slower, 128-d, 100,000 vectors
    if L.BAND[0] <= r["lo"] and r["hi"] <= L.BAND[1]:
        gap = "closed (the interval lies inside [0.97, 1.03])"
    elif r["lo"] <= 1.0 <= r["hi"]:
        gap = "closed (the interval contains 1.00)"
    elif r["lo"] > 1.0:
        gap = "the build gap persists, the JVM wheel builds faster"
    else:
        gap = "reversed, the native wheel builds faster"
    gap += f" (vec128 build_s native / JVM {r['med']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]; the earlier profile read 1.64)"
print(f"\n## The earlier build gap (vec128, 100,000 x 128-d)\n\n- {gap}")

print("\n## Rows for the docs (native / JVM, 95% CI, verdict; only read figures)\n")
for title, name in (("Index build", "build_s"), ("find_nearest, default beam, p50", "fn_def_p50_ms"), ("find_nearest, safe beam, p50", "fn_safe_p50_ms"),
                    ("SQL vectorNeighbors, default beam, p50", "sql_def_p50_ms"), ("SQL vectorNeighbors, safe beam, p50", "sql_safe_p50_ms"),
                    ("Peak memory of the process", "peak_rss_mib")):
    print(f"- **{title}**")
    for unit in s.units:
        f = figures.get(f"{unit}/{name}")
        if not f or not f["native_over_jvm"] or not L.FINAL or s.smoke:
            continue
        nj = f["native_over_jvm"]
        if f["verdict"].startswith(("WEAK", "INVALID", "NOT READ", "inconclusive")):
            continue
        print(f"  - {plan.NAME[unit]}: {nj['med']:.3f} [{nj['lo']:.3f}, {nj['hi']:.3f}], {nj['pairs']} clean pairs, {f['verdict'] if f['gating'] else 'reported only'}")
sys.exit(s.finish(figures, weak_units, {"build_gap": gap, "recall_native_jvm": recall_rows}))

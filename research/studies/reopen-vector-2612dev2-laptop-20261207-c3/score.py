#!/usr/bin/env python3
"""score.py STUDY OUTDIR: the verdicts of PREREG.md, written before any timed run. STUDY: smoke or main.

A round's value of a figure for an arm is the median of that arm's three fresh processes of the round. Per figure the ratio native / JVM
from ab.py with its 95% interval and the A/A control (native Z / native A). Gating figures: plan.GATE. Prints the report (markdown): the
verdicts, what a user pays (absolute medians), the heap sweep, the warm-up reading and the rows for the docs. Writes OUTDIR/verdict.json
and ab.txt. Exit 0 when every gating figure is read, else 3.
"""
import glob
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan  # noqa: E402
import scorelib as L  # noqa: E402
from scorelib import fmt  # noqa: E402

s = L.Study(sys.argv[1], sys.argv[2], plan.units(sys.argv[1]), plan.reps)
figures, weak_units = {}, []
print(f"# Reopening an existing database, native against JVM: {s.study}\n")
print("Ratios are native / JVM, median of the per-round ratios [95% interval]; below 1 native is faster (time) or smaller (memory). Each "
      "round's value is the median of 3 fresh processes. Round 0 is dropped by ab.py. gate = the figure decides.")
print("\n| unit | figure | gate | clean pairs | native / JVM [95% CI] | verdict | A/A native Z / A [95% CI] | why not read |\n|---|---|---|---|---|---|---|---|")
for unit in s.units:
    if unit in s.not_run:
        continue
    unit_bad = s.checks(unit) if not s.smoke else []
    names = [n for n in s.names(unit) if n != "heap_max_mib"]
    for name in sorted(set(names) | set(plan.GATE[unit]), key=lambda n: (n not in plan.GATE[unit], n)):
        key, gating = f"{unit}/{name}", name in plan.GATE[unit] and not s.smoke
        nj = L.inverted(s.ab(unit, name, "B"))
        za = s.ab(unit, name, "Z")
        memory = name.endswith("_mib")
        words = ("native smaller", "JVM smaller") if memory else ("native faster", "JVM faster")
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

FIGS = ("open_s", "import_s", "open_only_s", "handle_s", "warm_up_s", "first_query_s", "q_med_s", "ready_s", "close_s", "total_s", "rss_open_mib",
        "rss_first_mib", "rss_end_mib", "peak_rss_mib", "vec_sql_med_s", "lookup_first_s", "lookup_med_s", "first_g_s", "g_med_s", "lookup_by_key_med_s")
print("\n## What a user pays: median over the rounds after 0 (absolute; seconds and MiB; descriptive)\n\n| unit | figure | native (A, Z) | JVM (B) |\n|---|---|---|---|")
for unit in s.units:
    for name in FIGS:
        n, j = s.level(unit, name, "AZ"), s.level(unit, name, "B")
        if n is not None or j is not None:
            print(f"| {unit} | {name} | {fmt(n)} | {fmt(j)} |")

# the untimed heap sweep
sweep = {}
for path in glob.glob(os.path.join(s.outdir, "side", "heap.*.txt")):
    _, arm, heap, _ = os.path.basename(path)[:-4].split(".")
    with open(path, errors="replace") as f:
        text = f.read()
    good = re.search(r"^CHECK ok d4\s*$", text, re.M) is not None
    values = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", text, re.M)}
    errors = re.findall(r"^(?:INFO tail )?([A-Za-z_.]*(?:Error|Exception)[^\n]{0,160})", text, re.M)
    sweep.setdefault((arm, heap), []).append((good, values, errors[-1] if errors else ""))


def mib(heap):
    return float(heap[:-1]) * (1024 if heap.endswith("g") else 1)


# three runs per heap in the study (KIT_SIDE); a dry run has fewer rounds
need = min(int(os.environ["KIT_SIDE"]), int(os.environ["KIT_MAXR"]))
print("\n## Heap sweep (untimed, information only): d4 at an explicit maximum heap\n\n| wheel | -Xmx | runs ok / runs | first_query_s, median of ok runs | peak_rss_mib, median of ok runs | an error line of a failed run |\n|---|---|---|---|---|---|")
floors = {}
for arm, wheel in (("A", "native"), ("B", "JVM")):
    for heap in sorted({h for a, h in sweep if a == arm}, key=mib):
        runs = sweep[(arm, heap)]
        okv = [v for good, v, _ in runs if good]
        errors = [e for good, _, e in runs if not good and e]
        print(f"| {wheel} | {heap} | {len(okv)} / {len(runs)} | {fmt(statistics.median([v['first_query_s'] for v in okv])) if okv else '-'} | "
              f"{fmt(statistics.median([v['peak_rss_mib'] for v in okv])) if okv else '-'} | {errors[0] if errors else ''} |")
    passing = [h for a, h in sweep if a == arm and len(sweep[(a, h)]) >= need and all(good for good, _, _ in sweep[(a, h)])]
    # the floor is the smallest tested heap from which every larger tested heap passed all its runs too
    ordered = sorted({h for a, h in sweep if a == arm}, key=mib)
    floor = None
    for h in reversed(ordered):
        if h not in passing:
            break
        floor = h
    floors[wheel] = floor
print("\nSmallest tested heap from which every run passed: " + ", ".join(f"{w} {h or 'none'}" for w, h in floors.items()))

print("\n## Warm-up reading (descriptive medians; worth it if d4 first > 3 x d4 median AND d4w first <= 1.5 x d4w median AND warm_up + first within 20% of d4 first)\n")
advice = {}
for wheel, arms in (("native", "AZ"), ("JVM", "B")):
    f4, q4 = s.level("d4", "first_query_s", arms), s.level("d4", "q_med_s", arms)
    fw, qw, wu = s.level("d4w", "first_query_s", arms), s.level("d4w", "q_med_s", arms), s.level("d4w", "warm_up_s", arms)
    if None in (f4, q4, fw, qw, wu):
        print(f"- {wheel}: not enough d4 and d4w rounds")
        continue
    worth = f4 > 3 * q4 and fw <= 1.5 * qw and abs(wu + fw - f4) <= 0.2 * f4
    advice[wheel] = worth
    print(f"- {wheel}: d4 first / median = {f4 / q4:.1f}; warm_up_s = {fmt(wu)}, first query after it / median = {fw / qw:.1f}; warm_up + first = {fmt(wu + fw)} s against d4 first = {fmt(f4)} s: warm-up worth it: {'yes' if worth else 'no'}")

ready = figures.get("d4/ready_s")
start_up = "not read"
if ready and ready["native_over_jvm"] and L.FINAL and not s.smoke:
    r = ready["native_over_jvm"]
    if r["pairs"] >= L.MIN_PAIRS and r["hi"] - r["lo"] <= L.MAX_WIDTH * r["med"] and not r["collision"] and not s.checks("d4"):
        start_up = "erased" if r["lo"] > 0.5 else "not shown to be erased"
        start_up += f" (d4 time to the first answer, native / JVM {r['med']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}])"
print(f"\n## Native start-up advantage after the first vector query (erased if the interval lies above 0.5)\n\n- {start_up}")

print("\n## Rows for the docs (native / JVM, 95% CI, verdict; only read figures)\n")
for title, name in (("Open an existing database", "open_s"), ("First query", "first_query_s"), ("Warm-up call", "warm_up_s"),
                    ("Time to the first answer", "ready_s"), ("Median of 100 further queries", "q_med_s"), ("Peak memory of the process", "peak_rss_mib")):
    print(f"- **{title}**")
    for unit in s.units:
        v = figures.get(f"{unit}/{name}")
        if not v or not v["native_over_jvm"] or not L.FINAL or s.smoke:
            continue
        nj = v["native_over_jvm"]
        if v["verdict"].startswith(("WEAK", "INVALID")):
            continue
        note = v["verdict"] if v["gating"] else "reported only"
        print(f"  - {plan.NAME[unit]}: {nj['med']:.3f} [{nj['lo']:.3f}, {nj['hi']:.3f}], {nj['pairs']} clean pairs, {note}")
sys.exit(s.finish(figures, weak_units, {"heap_floor": floors, "warm_up_worth_it": advice, "start_up_advantage": start_up}))

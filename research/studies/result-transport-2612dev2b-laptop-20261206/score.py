#!/usr/bin/env python3
"""score.py STUDY OUTDIR: the verdicts of PREREG.md, written before any timed run. STUDY: smoke, main or rest.

Per width and figure <path>_<count> the ratio native / JVM from ab.py with its 95% interval and the A/A control (native Z / native A).
Gating figures: the study's paths at 100k and 1M rows. Prints the report (markdown) and writes OUTDIR/verdict.json and ab.txt.
Exit 0 when every gating figure is read, else 3.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan  # noqa: E402
import scorelib as L  # noqa: E402
from scorelib import fmt  # noqa: E402

ROWPATHS = ("iter_dicts", "to_list", "to_json_list", "iter_json_batches")
COLPATHS = plan.COLUMNAR
s = L.Study(sys.argv[1], sys.argv[2], plan.units(sys.argv[1]), plan.reps)
paths = plan.PATHS[s.study]
figures, weak_units, errs, digest_findings, outliers = {}, [], [], [], []

print(f"# Result transport, native against JVM: {s.study}\n")
print("Cells: native / JVM time ratio, median of the per-round ratios [95% interval]; below 1 native is faster. N native faster, J JVM "
      "faster, = no difference, ? not resolved, W weak, I invalid, E error. 1k rows are reported only (round 0 dropped by ab.py).")
for unit in s.units:
    if unit in s.not_run:
        continue
    unit_bad = s.checks(unit) if not s.smoke else []
    names = set(s.names(unit))
    erred = {(r["arm"], n) for r in s.good if r["unit"] == unit for n, _ in r["errors"]}
    table = {}
    for path in paths:
        for label, nominal in zip(plan.LABELS, plan.NOMINAL):
            if not plan.allowed(unit, path, nominal):
                continue
            name, key = f"{path}_{label}", f"{unit}/{path}_{label}"
            gating = label in plan.GATE_LABELS and not s.smoke
            ba, za = s.ab(unit, name, "B"), s.ab(unit, name, "Z")
            nj = L.inverted(ba)
            native_err, jvm_err = any(x in erred for x in (("A", name), ("Z", name))), ("B", name) in erred
            weak, aa = [], []
            if nj is None:
                if native_err or jvm_err:
                    verdict, code = "ERR " + ("both" if native_err and jvm_err else "native" if native_err else "JVM"), "E"
                    errs.append(f"{unit} {name}: {verdict}")
                else:
                    weak.append("no pairs")
                    verdict, code = "WEAK", "W"
            else:
                if ba["pairs"] < L.MIN_PAIRS:
                    weak.append(f"{ba['pairs']} clean pairs")
                if ba["hi"] - ba["lo"] > L.MAX_WIDTH * ba["med"]:
                    weak.append("interval wider than 0.10 x median")
                if za is None or za["med"] is None or za["pairs"] < L.MIN_PAIRS:
                    aa.append("A/A has fewer than 10 clean pairs")
                elif not (za["lo"] <= 1.0 <= za["hi"]) and not (ba["hi"] < za["lo"] or ba["lo"] > za["hi"]):
                    aa.append("A/A excludes 1.00 and overlaps the B/A interval")
                if ba["collision"] or (za and za["collision"]):
                    verdict, code = "INVALID (another timed job overlapped)", "I"
                    weak.append("collision")
                elif ba["pairs"] < L.MIN_PAIRS:
                    verdict, code = "WEAK", "W"
                elif aa:
                    verdict, code = "INVALID (A/A)", "I"
                elif weak:
                    verdict, code = "WEAK", "W"
                else:
                    verdict = L.direction(nj)
                    code = {"native faster": "N", "JVM faster": "J", "no difference": "=", "not resolved": "?"}[verdict]
            if unit_bad:
                verdict, code = "INVALID (the unit's checks)", "I"
            if gating and (weak or aa):
                weak_units.append(unit)
            if s.smoke:
                verdict = "not read (rehearsal)"
            elif not L.FINAL:
                verdict, code = "NOT READ (partial)", "-"
            figures[key] = {"verdict": verdict, "gating": gating, "reasons": weak + aa, "native_over_jvm": nj, "aa_native": za}
            table[(path, label)] = (code, nj)
            if gating and code in "NJ" and nj and not 1 / 1.5 <= nj["med"] <= 1.5:
                outliers.append(f"{unit} {name}: native / JVM {nj['med']:.2f} [{nj['lo']:.2f}, {nj['hi']:.2f}]")
    dn = {(p, h) for r in s.good if r["unit"] == unit and r["arm"] in "AZ" for p, h in r["digests"].items()}
    dj = {(p, h) for r in s.good if r["unit"] == unit and r["arm"] == "B" for p, h in r["digests"].items()}
    for p in sorted({p for p, _ in dn} & {p for p, _ in dj}):
        hn, hj = {h for q, h in dn if q == p}, {h for q, h in dj if q == p}
        if hn != hj:
            digest_findings.append(f"{unit}: the decoded first 20 rows of {p} differ between the wheels")
    print(f"\n## {unit}\n\n| path | 1k (reported) | 100k | 1M |\n|---|---|---|---|")
    for path in paths:
        row = []
        for label in plan.LABELS:
            c = table.get((path, label))
            row.append("-" if c is None else c[0] if c[1] is None or s.smoke or not L.FINAL else f"{c[1]['med']:.3f} [{c[1]['lo']:.3f}, {c[1]['hi']:.3f}] {c[0]}")
        print(f"| {path} | " + " | ".join(row) + " |")
    print("\nMedian milliseconds as native / JVM (rounds after 0):\n\n| path | 1k | 100k | 1M |\n|---|---|---|---|")
    for path in paths:
        row = []
        for label in plan.LABELS:
            n, j = s.level(unit, f"{path}_{label}", "A"), s.level(unit, f"{path}_{label}", "B")
            row.append("-" if f"{path}_{label}" not in names else f"{'-' if n is None else fmt(n * 1000)} / {'-' if j is None else fmt(j * 1000)}")
        print(f"| {path} | " + " | ".join(row) + " |")
    for name in ("peak_rss_mib", "timed_phase_s"):
        nj = L.inverted(s.ab(unit, name, "B"))
        ci = f"{nj['med']:.3f} [{nj['lo']:.3f}, {nj['hi']:.3f}], {nj['pairs']} clean pairs" if nj else "no pairs"
        print(f"\n{name}, reported only: native {fmt(s.level(unit, name, 'A'))}, JVM {fmt(s.level(unit, name, 'B'))}, native / JVM {ci}")
    print("\nFastest path of this run per wheel, by median, among the figures that were read (read it with the intervals above):\n")
    print("| count | native rows | JVM rows | native columnar | JVM columnar |\n|---|---|---|---|---|")
    for label in plan.GATE_LABELS:
        row = []
        for group in (ROWPATHS, COLPATHS):
            for arm in "AB":
                c = [(s.level(unit, f"{p}_{label}", arm), p) for p in group if table.get((p, label), ("",))[0] in ("N", "J", "=", "?")]
                c = [x for x in c if x[0] is not None]
                row.append(f"{min(c)[1]} {fmt(min(c)[0] * 1000)} ms" if c else "-")
        print(f"| {label} | " + " | ".join(row) + " |")

print("\n## Verdicts of the gating figures (100k and 1M rows)\n\n| figure | verdict | clean pairs | native / JVM [95% CI] | A/A native Z / A [95% CI] | why not read |\n|---|---|---|---|---|---|")
for key, v in figures.items():
    if v["gating"]:
        nj, za = v["native_over_jvm"], v["aa_native"]
        shown = L.FINAL and nj
        print(f"| {key} | {v['verdict']} | {nj['pairs'] if nj else 0} | " + (f"{nj['med']:.3f} [{nj['lo']:.3f}, {nj['hi']:.3f}]" if shown else "-") + " | "
              + (f"{za['med']:.3f} [{za['lo']:.3f}, {za['hi']:.3f}]" if L.FINAL and za and za["med"] is not None else "-") + f" | {'; '.join(v['reasons'])} |")
for title, items in (("Outliers (a read gating figure where one wheel is more than 1.5 times slower)", outliers),
                     ("Errors (a path that no run of one wheel produced)", errs), ("Decoded rows that differ between the wheels", digest_findings)):
    print(f"\n{title}:\n\n" + "\n".join("- " + x for x in items or ["none"]))
sys.exit(s.finish(figures, weak_units, {"outliers": outliers, "errors": errs, "digest_findings": digest_findings}))

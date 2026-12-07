#!/usr/bin/env python3
"""own-vector-filter-scanbelow-rerun-20261108.py: scores rules T58 and T59 (research/filter-scanbelow-rerun-SECTION-20261108.md) from the rows of run_scanbelow.sh and compares them with the fix9 rows.
Every number of the report comes from here; the T26 to T29 bars are the ones of the old scorer (own-vector-t26-t29-filter-20261108.py), restated below.

Run:   uv run --no-project python -I own-vector-filter-scanbelow-rerun-20261108.py --pinned SHA12 [--suffix SUF] [--datasets sift128,dbpedia768] [--out FILE.md]
       uv run --no-project python -I own-vector-filter-scanbelow-rerun-20261108.py --selftest
Reads: results-filter-scanbelow-<sha12>-<ds><suffix>/filter.jsonl (tag own-vector-20261107-fix11, n=100000) and, for the comparison, results/filter.jsonl (tag own-vector-20261107-fix9), both under
$BUILD_SCRATCH/own-vector-20261107. Starts nothing, writes only --out. Exit 0 = every validity check passed (the verdicts are in the report)."""
import argparse
import json
import os
import subprocess
import sys
import tempfile

B = "$BUILD_SCRATCH/own-vector-20261107"
TAG9, TAG11, N = "own-vector-20261107-fix9", "own-vector-20261107-fix11", 100000
CAP1 = "maxSegments=1,mergeFan=2,mergeRatePerSec=0"
ARMS = [("graph (live)", "graph", ""), ("graph (sealed)", "graph", "sealed=true"), ("tier default", "tier", ""), ("tier cap 1", "tier", CAP1)]
PATTERNS, SELS, EFS = ("random", "range", "clustered"), (0.5, 0.1, 0.01, 0.001), (50, 100, 200)
SETTINGS = (0.03, 0.1, 0.0)  # 0.0 = the same-build control, the option not given
T26_EXACT, T26_FB = 0.9995, 0.999      # bars of T26 (unchanged)
T27_DROP, T28_RATIO = 0.02, 3.0        # bars of T27 and T28 (unchanged)
EQ_TOL, SAMPLING_COST, NEAR = 0.0005, 1.05, 1.3  # T58 answers-equal tolerance (the T26 float-tie slack), T59 sampling cost, DECISIONS #240 near band


def now():
    return subprocess.run(["date", "+%Y-%m-%d %H:%M KST"], capture_output=True, text=True, check=True).stdout.strip()


def read(path, tag, ds):
    """latest row per key; key = (index, ctor, pattern, sel, ef, setting); setting = scan_below or 0.0"""
    best = {}
    if not os.path.exists(path):
        return best
    for line in open(path, encoding="utf-8"):
        if not line.startswith("{"):
            continue
        r = json.loads(line)
        if r.get("cmd") != "filter" or r.get("harness") != tag or r.get("dataset") != ds or r.get("n") != N or r.get("recall10") is None or r.get("pattern") is None:
            continue
        k = (r["index"], r["ctor"], r["pattern"], round(float(r["sel"]), 6), int(r["sweep_val"]), round(float(r.get("scan_below") or 0.0), 6))
        if k not in best or r.get("ts", "") >= best[k].get("ts", ""):
            best[k] = r
    return best


def row(rows, arm, pat, sel, ef, st):
    return rows.get((arm[1], arm[2], pat, sel, ef, st))


def layout(r, arm):
    """the segment layout a row's answers came from: tier arms carry tier_segmentSizes (None = unknown); graph arms have no such column, one graph, always ''"""
    return r.get("tier_segmentSizes") if arm[1] == "tier" else ""


def same_layout(a, b, arm):
    """Amendment 1 of T58: answers are compared only between rows of equal layout; an unknown tier layout is not equal"""
    la, lb = layout(a, arm), layout(b, arm)
    return la is not None and la == lb


def fmt(x, d=4):
    return "n/a" if x is None else f"{x:.{d}f}"


def score_ds(ds, new, old, pinned, L, prob):
    p = L.append
    p(f"## {ds}")
    p("")
    # validity: every cell of every (arm, setting) present, cpus 4, sources, scan_below read back
    want = 0
    for arm in ARMS:
        for st in SETTINGS:
            for ef in EFS:
                for pat in ("none", "all") + PATTERNS:
                    for sel in ((1.0,) if pat in ("none", "all") else SELS):
                        if ef == 200 and pat not in ("none", "all") and sel > 0.011:
                            continue
                        want += 1
                        r = new.get((arm[1], arm[2], pat, sel, ef, st))
                        if r is None:
                            prob.append(f"{ds}: missing row {arm[0]} {pat} s={sel} ef={ef} scan_below={st}")
                            continue
                        if r.get("cpus") != 4:
                            prob.append(f"{ds}: {arm[0]} scan_below={st} cpus={r.get('cpus')} (not 4)")
                        if not str(r.get("sources", "")).startswith("tiervec@") or r.get("sources") != next(iter(new.values())).get("sources"):
                            prob.append(f"{ds}: {arm[0]} scan_below={st} sources {r.get('sources')}")
                        if st > 0 and (r.get("scan_below") != st or r.get("tier_failures") not in (None, 0, 0.0)):
                            prob.append(f"{ds}: {arm[0]} scan_below column {r.get('scan_below')} for setting {st} or tier_failures {r.get('tier_failures')}")
    p(f"Rows read: {len(new)} of the pinned rerun (the registered grid has {want} rows for the 4 arms x 3 settings, plus the flat arm), {len(old)} fix9 rows. `sources` of the rerun: {next(iter(new.values())).get('sources') if new else 'none'}; pinned build `{pinned}`.")
    p("")
    # T26
    bad = []
    for k, r in new.items():
        if r.get("violations") or r.get("duplicates") or r.get("exceptions"):
            bad.append(f"{k}: violations {r.get('violations')} duplicates {r.get('duplicates')} exceptions {r.get('exceptions')}")
        if k[2] in PATTERNS and (r.get("fallback_any_share") or 0.0) >= T26_FB and r["recall10"] < T26_EXACT and k[0] != "flat":
            bad.append(f"{k}: exact path (fallback_any_share {r.get('fallback_any_share')}) but recall10 {r['recall10']}")
        if k[0] == "flat" and k[2] in PATTERNS and r["recall10"] < T26_EXACT:
            bad.append(f"{k}: flat recall10 {r['recall10']}")
    p(f"### T26 correctness (unchanged): **{'HOLDS' if not bad else 'FAILS'}** over {len(new)} rows" + ("" if not bad else ": " + "; ".join(bad[:8])))
    p("")
    # T58b: T28 at s=0.01 without the escape clause
    for st in (0.03, 0.1):
        p(f"### T58 b: T28 at s = 0.01, scanBelow {st}, p50 at most {T28_RATIO} times the unfiltered p50 of the same arm, setting and ef, WITHOUT the exact-scan clause")
        p("")
        p("| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | scan-first share of queries | fix9 ratio | verdict |")
        p("|---|---|---|---|---|---|---|---|---|")
        hold = tot = 0
        for arm in ARMS:
            for pat in PATTERNS:
                for ef in EFS:
                    r, u = row(new, arm, pat, 0.01, ef, st), row(new, arm, "none", 1.0, ef, st)
                    if r is None or u is None:
                        continue
                    ratio = r["p50_us"] / u["p50_us"]
                    f9, f9u = row(old, arm, pat, 0.01, ef, 0.0), row(old, arm, "none", 1.0, ef, 0.0)
                    f9r = f9["p50_us"] / f9u["p50_us"] if f9 and f9u else None
                    ok = ratio <= T28_RATIO
                    tot += 1
                    hold += ok
                    sf = 1.0 - (r.get("walk_then_scan_any_share") or 0.0) if (r.get("fallback_any_share") or 0.0) >= 0.5 else 0.0
                    p(f"| {arm[0]} | {pat} | {ef} | {u['p50_us']:.1f} | {r['p50_us']:.1f} | {ratio:.2f} | {sf:.3f} | {fmt(f9r, 2)} | {'HOLDS' if ok else 'FAILS'} |")
        p("")
        p(f"**T58 b at scanBelow {st}: {'HOLDS' if tot and hold == tot else 'FAILS'}** ({hold} of {tot} cells hold; the registered reading is the setting 0.03).")
        p("")
    # T58c (with Amendment 1): answers equal at s = 0.5 and 0.1 for scanBelow 0.03, compared only between rows of equal layout
    NC = "not comparable (layout differs)"
    p("### T58 c: scanBelow 0.03 at s = 0.5 and 0.1 gives the answers of the walk (recall10 within 0.0005 of the same-build control and of the fix9 row, and no scan-first path); Amendment 1: a comparison is made only between rows of equal `tier_segmentSizes`")
    p("")
    p("| arm | pattern | ef | s | recall10 at 0.03 | fix9 | control (off) | max abs diff (comparable legs) | calls_p50_frac at 0.03 | verdict |")
    p("|---|---|---|---|---|---|---|---|---|---|")
    stats = {}  # arm name -> [holds, fails, not comparable, cells, fix9 legs dropped]
    walk_fail = []
    worst9 = worstc = 0.0
    for arm in ARMS:
        stt = stats.setdefault(arm[0], [0, 0, 0, 0, 0])
        for pat in PATTERNS:
            for ef in (50, 100):
                for s in (0.5, 0.1):
                    r, c, f9 = row(new, arm, pat, s, ef, 0.03), row(new, arm, pat, s, ef, 0.0), row(old, arm, pat, s, ef, 0.0)
                    if r is None or c is None:
                        continue
                    stt[3] += 1
                    walk = (r.get("calls_p50_frac") or 0.0) < 0.5  # a property of this row alone: not an answers-equal comparison, so not affected by the amendment
                    if not walk:
                        walk_fail.append(f"{arm[0]} {pat} ef={ef} s={s} calls_p50_frac {r.get('calls_p50_frac')}")
                    if not same_layout(r, c, arm):
                        stt[2] += 1
                        p(f"| {arm[0]} | {pat} | {ef} | {s} | {r['recall10']:.4f} | {fmt(f9 and f9['recall10'])} | {c['recall10']:.4f} | n/a | {r.get('calls_p50_frac', 0):.3f} | {NC} |")
                        continue
                    dc = abs(r["recall10"] - c["recall10"])
                    d9 = abs(r["recall10"] - f9["recall10"]) if f9 and same_layout(r, f9, arm) else None
                    if f9 and d9 is None:
                        stt[4] += 1
                    worst9, worstc = max(worst9, d9 or 0.0), max(worstc, dc)
                    ok = dc <= EQ_TOL and (d9 is None or d9 <= EQ_TOL) and walk
                    stt[0 if ok else 1] += 1
                    p(f"| {arm[0]} | {pat} | {ef} | {s} | {r['recall10']:.4f} | {fmt(f9 and f9['recall10'])} | {c['recall10']:.4f} | {fmt(max(dc, d9 or 0.0))} | {r.get('calls_p50_frac', 0):.3f} | {'HOLDS' if ok else 'FAILS'} |")
    p("")
    p("| arm | cells | comparable | not comparable (layout differs) | hold | fail | fix9 leg dropped (fix9 layout differs) | verdict for the arm |")
    p("|---|---|---|---|---|---|---|---|")
    undec, failing = [], []
    for arm in ARMS:
        h, f, nc, cells, d9n = stats[arm[0]]
        if cells and nc * 2 > cells:
            v = "not decidable from this run"
            undec.append(arm[0])
        elif f or any(w.startswith(arm[0] + " ") for w in walk_fail):
            v = "FAILS"
            failing.append(arm[0])
        else:
            v = "HOLDS" if cells else "no cells"
        p(f"| {arm[0]} | {cells} | {h + f} | {nc} | {h} | {f} | {d9n} | {v} |")
    p("")
    tot_nc, tot_cells = sum(x[2] for x in stats.values()), sum(x[3] for x in stats.values())
    if failing:
        head = f"FAILS for {', '.join(failing)}"
    elif undec:
        head = f"NOT DECIDABLE from this run for {', '.join(undec)} (no pass claim); the other arms hold"
    else:
        head = "HOLDS"
    p(f"**T58 c: {head}** ({sum(x[0] for x in stats.values())} cells hold, {sum(x[1] for x in stats.values())} fail, {tot_nc} of {tot_cells} not comparable (layout differs); largest abs diff against fix9 {worst9:.4f}, against the same-build control {worstc:.4f}, over comparable legs only). "
      "Equality of recall10 is the check the rows allow: they hold no answers. The walk-path check (calls_p50_frac below 0.5) needs no second row and is applied to every cell: " + (f"{len(walk_fail)} violations: {'; '.join(walk_fail[:5])}." if walk_fail else "no violations."))
    p("")
    # T59a: sampling cost at s = 0.5, ef 100
    for st in (0.03, 0.1):
        p(f"### T59 a: the cost of the 256-call sample at s = 0.5, ef 100, scanBelow {st}: p50 at most {SAMPLING_COST} times the fix9 row (the same-build control beside it)")
        p("")
        p("| arm | pattern | p50 us at scanBelow | fix9 p50 us | ratio to fix9 | control p50 us | ratio to control | control/fix9 | verdict (against fix9) |")
        p("|---|---|---|---|---|---|---|---|---|")
        hold = tot = 0
        for arm in ARMS:
            for pat in PATTERNS:
                r, c, f9 = row(new, arm, pat, 0.5, 100, st), row(new, arm, pat, 0.5, 100, 0.0), row(old, arm, pat, 0.5, 100, 0.0)
                if r is None or f9 is None:
                    continue
                q9 = r["p50_us"] / f9["p50_us"]
                qc = r["p50_us"] / c["p50_us"] if c else None
                ok = q9 <= SAMPLING_COST
                tot += 1
                hold += ok
                p(f"| {arm[0]} | {pat} | {r['p50_us']:.1f} | {f9['p50_us']:.1f} | {q9:.3f} | {fmt(c and c['p50_us'], 1)} | {fmt(qc, 3)} | {fmt(c and c['p50_us'] / f9['p50_us'], 3)} | {'HOLDS' if ok else 'FAILS'} |")
        p("")
        p(f"**T59 a at scanBelow {st}: {'HOLDS' if tot and hold == tot else 'FAILS'}** ({hold} of {tot}). The column control/fix9 is the build and run-to-run spread with the option off: a ratio to fix9 inside that spread is not the sampling.")
        p("")
    # T59b: the T27 clustered gap, descriptive
    p("### T59 b (descriptive, no bar): the clustered gap of T27 at s = 0.1, and what scanBelow 0.1 does to it")
    p("")
    p("| arm | pattern | ef | unfiltered recall10 (control) | recall10 off | recall10 at 0.03 | recall10 at 0.1 | path at 0.1 (scan-first share) | p50 us off | p50 us at 0.1 | ratio 0.1 / off |")
    p("|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in ARMS:
        for pat in PATTERNS:
            for ef in (50, 100):
                o, a, b2, u = row(new, arm, pat, 0.1, ef, 0.0), row(new, arm, pat, 0.1, ef, 0.03), row(new, arm, pat, 0.1, ef, 0.1), row(new, arm, "none", 1.0, ef, 0.0)
                if not (o and a and b2 and u):
                    continue
                sf = 1.0 - (b2.get("walk_then_scan_any_share") or 0.0) if (b2.get("calls_p50_frac") or 0.0) >= 0.5 else 0.0
                p(f"| {arm[0]} | {pat} | {ef} | {u['recall10']:.4f} | {o['recall10']:.4f} | {a['recall10']:.4f} | {b2['recall10']:.4f} | {sf:.3f} | {o['p50_us']:.1f} | {b2['p50_us']:.1f} | {b2['p50_us'] / o['p50_us']:.2f} |")
    p("")
    p("The T27 bar (recall10 at s = 0.5 and 0.1 at least the unfiltered recall10 minus 0.02) is restated per cell by the old scorer; this table only shows the rerun beside the control and the p50 cost of the scan at scanBelow 0.1. "
      "The path column counts a query as scan-first when its call count is at least half of n (calls_p50_frac at least 0.5) and not above the scan-first bound.")
    p("")
    # near band
    near = []
    for arm in ARMS:
        for pat in PATTERNS:
            for s in SELS:
                for ef in (50, 100):
                    a, b2, o = row(new, arm, pat, s, ef, 0.03), row(new, arm, pat, s, ef, 0.1), row(new, arm, pat, s, ef, 0.0)
                    if a and o and max(a["p50_us"], o["p50_us"]) / min(a["p50_us"], o["p50_us"]) < NEAR:
                        near.append((arm[0], pat, s, ef))
    p(f"Repetition (n = 1 per cell, one JVM per arm and setting): any claim of {NEAR}x or more between two settings needs 5 or more JVMs per arm (DECISIONS #240). Cells where scanBelow 0.03 and the control are within {NEAR}x: {len(near)} of {len(ARMS) * len(PATTERNS) * len(SELS) * 2} (not a finding either way).")
    p("")


def build_report(pinned, suffix, dss):
    L, prob = [], []
    L.append("# Own-vector filter scan-below rerun: rules T58 and T59 scored mechanically (n=1 per cell)")
    L.append("")
    L.append(f"Generated {now()} by own-vector-filter-scanbelow-rerun-20261108.py from `results-filter-scanbelow-{pinned}-<ds>{suffix}/filter.jsonl` (tag {TAG11}) and `results/filter.jsonl` (tag {TAG9}). Read only, nothing typed. "
             "Every cell is n=1: DESCRIPTIVE under DECISIONS #240. Rule text: `research/filter-scanbelow-rerun-SECTION-20261108.md`.")
    L.append("")
    for ds in dss:
        new = read(f"{B}/results-filter-scanbelow-{pinned}-{ds}{suffix}/filter.jsonl", TAG11 + ("-smoke" if suffix else ""), ds)
        old = read(f"{B}/results/filter.jsonl", TAG9, ds)
        if not new:
            prob.append(f"{ds}: no rows")
            L.append(f"## {ds}\n\nVOID: no rows.\n")
            continue
        score_ds(ds, new, old, pinned, L, prob)
    L.append("## Validity")
    L.append("")
    L.extend(["- VOID: " + x for x in prob] if prob else ["- every (arm, setting, cell) row present, cpus 4, one `sources` value starting `tiervec@`, `scan_below` read back equal to the setting, tier_failures 0: all hold"])
    return "\n".join(L) + "\n", prob


def selftest():
    def gen(ds, hold, d, mode):
        with open(os.path.join(d, "filter.jsonl"), "w") as f:
            for arm in ARMS:
                for st in SETTINGS:
                    for ef in EFS:
                        for pat in ("none", "all") + PATTERNS:
                            for sel in ((1.0,) if pat in ("none", "all") else SELS):
                                if ef == 200 and pat not in ("none", "all") and sel > 0.011:
                                    continue
                                p50 = 100.0 * ef / 50
                                if pat in PATTERNS and sel <= 0.01:
                                    p50 = 2.0 * p50 if (st > 0 and hold) else 8.0 * p50
                                if pat in PATTERNS and sel == 0.5 and st > 0 and mode == "slow":
                                    p50 *= 1.2
                                r = {"cmd": "filter", "harness": TAG11, "dataset": ds, "n": N, "index": arm[1], "ctor": arm[2], "pattern": pat, "sel": sel, "sweep_val": ef, "recall10": 0.99 if sel >= 0.1 else 1.0, "p50_us": p50,
                                     "violations": 0, "duplicates": 0, "exceptions": 0, "cpus": 4, "sources": "tiervec@" + "a" * 40, "tier_failures": 0 if arm[1] == "tier" else None, "tier_segmentSizes": "1000;100" if arm[1] == "tier" else None,
                                     "calls_p50_frac": 0.1 if sel >= 0.1 else 1.0, "fallback_any_share": 0.0 if sel >= 0.1 else 1.0, "walk_then_scan_any_share": 0.0, "ts": "x"}
                                if st > 0:
                                    r["scan_below"] = st
                                if arm[1] == "tier" and st == 0.03 and mode in ("layout", "samelayout") and sel >= 0.1 and pat in PATTERNS:
                                    r["recall10"] = 0.988  # 0.002 below the control: the build, or the option?
                                    if mode == "layout":
                                        r["tier_segmentSizes"] = "900;200"  # seal timing differed in this build
                                f.write(json.dumps(r) + "\n")
                                if st == 0.0:  # fix9 rows are the control's twin (same p50 at s = 0.5)
                                    r9 = dict(r, harness=TAG9)
                                    r9.pop("scan_below", None)
                                    open(os.path.join(d, "fix9.jsonl"), "a").write(json.dumps(r9) + "\n")
    global B
    old_b = B
    try:
        for mode in ("good", "slow", "late", "layout", "samelayout"):
            with tempfile.TemporaryDirectory() as t:
                B = t
                os.makedirs(f"{t}/results-filter-scanbelow-abc-sift128")
                gen("sift128", mode != "late", f"{t}/results-filter-scanbelow-abc-sift128", mode)
                os.makedirs(f"{t}/results")
                os.replace(f"{t}/results-filter-scanbelow-abc-sift128/fix9.jsonl", f"{t}/results/filter.jsonl")
                text, prob = build_report("abc", "", ["sift128"])
                assert prob == [], prob
                assert ("T59 a at scanBelow 0.03: HOLDS" in text) == (mode != "slow"), mode
                if mode == "layout":  # Amendment 1: differing layouts are neither a hold nor a fail; the tier arms are not decidable, the graph arms still hold
                    assert "not comparable (layout differs)" in text and "NOT DECIDABLE from this run for tier default, tier cap 1 (no pass claim)" in text, mode
                    assert "| tier default | 12 | 0 | 12 | 0 | 0 | 0 | not decidable from this run |" in text and "| graph (live) | 12 | 12 | 0 | 12 | 0 | 0 | HOLDS |" in text, mode
                    assert "T58 c: HOLDS**" not in text and "T58 c: FAILS" not in text, mode
                    continue
                if mode == "samelayout":  # the same layout and a recall difference of 0.002 is the option's: it fails, as before the amendment
                    assert "**T58 c: FAILS for tier default, tier cap 1**" in text and "| tier default | 12 | 12 | 0 | 0 | 12 | 0 | FAILS |" in text, mode
                    continue
                assert ("**T58 b at scanBelow 0.03: HOLDS**" in text) == (mode == "good" or mode == "slow"), mode
                assert "**T58 c: HOLDS**" in text and "T26 correctness (unchanged): **HOLDS**" in text, mode
        with tempfile.TemporaryDirectory() as t:  # a missing arm and a wrong cpu count are VOID
            B = t
            os.makedirs(f"{t}/results-filter-scanbelow-abc-sift128")
            gen("sift128", True, f"{t}/results-filter-scanbelow-abc-sift128", "good")
            os.makedirs(f"{t}/results")
            os.replace(f"{t}/results-filter-scanbelow-abc-sift128/fix9.jsonl", f"{t}/results/filter.jsonl")
            lines = [ln for ln in open(f"{t}/results-filter-scanbelow-abc-sift128/filter.jsonl") if '"tier"' not in ln or '"scan_below": 0.1' not in ln]
            lines = [ln.replace('"cpus": 4', '"cpus": 5') if '"graph"' in ln and '"scan_below": 0.03' in ln else ln for ln in lines]
            open(f"{t}/results-filter-scanbelow-abc-sift128/filter.jsonl", "w").writelines(lines)
            _, prob = build_report("abc", "", ["sift128"])
            assert any("missing row" in x for x in prob) and any("cpus=5" in x for x in prob), prob[:3]
    finally:
        B = old_b
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pinned")
    ap.add_argument("--suffix", default="")
    ap.add_argument("--datasets", default="sift128,dbpedia768")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not a.pinned:
        ap.error("--pinned is required")
    text, prob = build_report(a.pinned, a.suffix, a.datasets.split(","))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    print(text)
    for x in prob:
        print("VOID:", x, file=sys.stderr)
    return 1 if prob else 0


if __name__ == "__main__":
    sys.exit(main())

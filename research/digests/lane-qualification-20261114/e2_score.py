#!/usr/bin/env python3
"""e2_score.py: the PRE-REGISTERED acceptance rules of E2 (cells) and E2L (resource lock), as scripts. The numbers are fixed here before any run; a change after a run is a new study.

  e2_score.py cells RESULTS.csv e2/ranges.json [--json OUT]    score one E2 results table (one row per run) against the n=3 ranges
  e2_score.py lock COND:PASS:ab-score.md ...                   score the E2L runs (the kit's ab-score.md per condition and pass)
  e2_score.py --selftest                                         synthetic inputs; no run needed

RESULTS.csv columns: e2_class, e2_arm, e2_block, run_id, rc, oom_killed, then the figure columns of the campaign rows (and their *_censored flags).
CELLS RULE. Ratios are paired inside a block: arm / the reference of its shape (a0 for S12, p0 for SP), in the figure's own unit (ratio > 1 is a larger value).
  per gating figure f with margin m_f (e2_ranges.py: max(own alone range, 0.03)) and n valid blocks, median ratio r, bootstrap 95% CI [lo, hi] of the median (10,000 resamples, seed 1):
  REJECT_f  : the whole CI lies beyond the margin band (hi < 1 - m_f or lo > 1 + m_f) AND n >= 3 (effect >= 2x), 5 (1.3x to 2x) or 10 (smaller)
  ACCEPT_f  : n >= 10 AND |r - 1| <= m_f AND the CI lies inside 1 +- 2 m_f
  otherwise UNDECIDED_f
  A/A (z arm / reference) per figure is clean when |r - 1| <= m_f and the CI is not wholly beyond the band.
  class and arm verdict: INVALID when fewer than 90% of the gating figures (or any headline figure) have a clean A/A;
    REJECTED when a headline figure is REJECT or at least max(2, 20%) of the gating figures are REJECT;
    ACCEPTED when no gating figure is REJECT and at least 90% are ACCEPT; else UNDECIDED (NOT-ACCEPTED when n = 10: a GRAY is final).
  p0 / a0 (the shape check) is INFO: SAME when its CI is inside 1 +- m_f for the headline figures, else SHIFTED.
LOCK RULE (E2L, figures n_tx_empty n_tx_insert j_ins_columns j_ins_arrow j_ins_dataframe n_ctl_point, condition c0 = no hog):
  per pass, a figure MOVED under condition C when |B/A(C) - B/A(c0)| > 0.03, or A/A(C) median is outside [0.97, 1.03], or A/A(C) CI width > max(2 x A/A(c0) width, 0.02);
  a condition MOVES a figure when it moved in BOTH passes. Verdict: MOVES (>= 2 figures moved), TOLERATED (no figure moved in either pass), else REPEAT (one declared rerun of that condition and c0, 2 new passes; then MOVES if >= 2 figures moved in the union of 4 passes, else TOLERATED).
"""
import csv
import json
import math
import random
import re
import statistics
import sys

MIN_CELL_N = {"accept": 10, "reject_big": 3, "reject_mid": 5, "reject_small": 10}
CI_RE = re.compile(r"([0-9.]+)\s*\[([0-9.]+),\s*([0-9.]+)\]")
LOCK_FIGS = ["n_tx_empty", "n_tx_insert", "j_ins_columns", "j_ins_arrow", "j_ins_dataframe", "n_ctl_point"]
BAND = 0.03
WIDTH_FLOOR = 0.02


def boot_ci(vals, resamples=10000, seed=1):
    r = random.Random(seed)
    n = len(vals)
    meds = sorted(statistics.median([vals[r.randrange(n)] for _ in range(n)]) for _ in range(resamples))
    return meds[int(0.025 * resamples)], meds[min(resamples - 1, int(0.975 * resamples))]


def figure_outcome(ratios, margin, resamples=10000):
    n = len(ratios)
    if n < 3:
        return "UNDECIDED", None
    med = statistics.median(ratios)
    lo, hi = boot_ci(ratios, resamples)
    beyond = hi < 1 - margin or lo > 1 + margin
    effect = max(med, 1 / med) if med > 0 else float("inf")
    need = MIN_CELL_N["reject_big"] if effect >= 2.0 else MIN_CELL_N["reject_mid"] if effect >= 1.3 else MIN_CELL_N["reject_small"]
    if beyond and n >= need:
        return "REJECT", (med, lo, hi)
    if n >= MIN_CELL_N["accept"] and abs(med - 1) <= margin and lo >= 1 - 2 * margin and hi <= 1 + 2 * margin:
        return "ACCEPT", (med, lo, hi)
    return "UNDECIDED", (med, lo, hi)


def aa_clean(ratios, margin, resamples=10000):
    if len(ratios) < 3:
        return False
    med = statistics.median(ratios)
    lo, hi = boot_ci(ratios, resamples)
    return abs(med - 1) <= margin and not (hi < 1 - margin or lo > 1 + margin)


def class_verdict(outcomes, aa_flags, headline, n):
    if not outcomes:
        return "NOT-RUN"
    gating = list(outcomes)
    if sum(1 for f in gating if aa_flags.get(f)) < math.ceil(0.9 * len(gating)) or any(f in outcomes and not aa_flags.get(f) for f in headline):
        return "INVALID"
    rej = [f for f in gating if outcomes[f] == "REJECT"]
    if any(f in headline for f in rej) or len(rej) >= max(2, math.ceil(0.2 * len(gating))):
        return "REJECTED"
    if not rej and sum(1 for f in gating if outcomes[f] == "ACCEPT") >= math.ceil(0.9 * len(gating)):
        return "ACCEPTED"
    return "NOT-ACCEPTED" if n >= MIN_CELL_N["accept"] else "UNDECIDED"


def valid_run(r):
    return str(r.get("rc", "0")).strip() in ("0", "0.0") and str(r.get("oom_killed", "")).strip().lower() not in ("true", "1")


def censored(r, fig):
    for c, v in r.items():
        if c.endswith("_censored") and str(v).strip().lower() == "true" and fig.startswith(c[: -len("_censored")]):
            return True
    return False


def value(r, fig):
    try:
        v = float(r.get(fig, ""))
    except ValueError:
        return None
    return v if v > 0 and not censored(r, fig) else None


def score_cells(rows, ranges, arms, resamples=10000):
    """arms: the ARMS table of e2_plan.py (shape, role). Returns {class: {arm: {...}}}."""
    out = {}
    for cls, cinfo in ranges["classes"].items():
        figs = {f: v["margin"] for f, v in cinfo["figures"].items() if v["role"] == "GATING"}
        crow = [r for r in rows if r.get("e2_class") == cls]
        if not crow or not figs:
            out[cls] = {}
            continue
        by = {(r["e2_arm"], int(r["e2_block"])): r for r in crow if valid_run(r)}
        n_blocks = len({int(r["e2_block"]) for r in crow})
        res = {}
        refs = {a["shape"]: n for n, a in arms.items() if a["role"] == "ref"}
        zs = {a["shape"]: n for n, a in arms.items() if a["role"] == "aa"}

        def ratios(num, den, f):
            out_r = []
            for k in sorted({b for (_a, b) in by}):
                a, b = by.get((num, k)), by.get((den, k))
                if a and b:
                    x, y = value(a, f), value(b, f)
                    if x and y:
                        out_r.append(x / y)
            return out_r
        for arm, a in arms.items():
            shape = a["shape"]
            if a["role"] != "beside":
                continue
            ref, z = refs[shape], zs[shape]
            outc, aa, detail = {}, {}, {}
            for f, m in figs.items():
                rr = ratios(arm, ref, f)
                outc[f], stat = figure_outcome(rr, m, resamples)
                detail[f] = {"n": len(rr), "median_ci": stat, "margin": m}
                aa[f] = aa_clean(ratios(z, ref, f), m, resamples)
            res[arm] = {"verdict": class_verdict(outc, aa, cinfo["headline"], n_blocks), "outcomes": outc, "aa_clean": aa, "detail": detail, "blocks": n_blocks}
        if "SP" in refs and "S12" in refs:
            shape = {}
            for f in cinfo["headline"]:
                rr = ratios(refs["SP"], refs["S12"], f)
                if len(rr) >= 3:
                    lo, hi = boot_ci(rr, resamples)
                    shape[f] = "SAME" if figs.get(f) and 1 - figs[f] <= lo and hi <= 1 + figs[f] else "SHIFTED"
            res["shape_check_info"] = shape
        out[cls] = res
    return out


def parse_scores(path):
    rows, on = {}, False
    for line in open(path):
        if line.startswith("## "):
            on = line.startswith("## Verdicts")
            continue
        if not on or not line.startswith("| ") or line.startswith("| figure") or line.startswith("|---"):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 10:
            continue
        ba, aa = CI_RE.search(c[6]), CI_RE.search(c[8])
        rows[c[0].strip("`")] = {"ba": tuple(float(x) for x in ba.groups()) if ba else None, "aa": tuple(float(x) for x in aa.groups()) if aa else None}
    return rows


def lock_moved(c_run, c0_run):
    """True when figure moved in this pass: ratio, A/A median or A/A width."""
    if c_run is None or c0_run is None or c_run["ba"] is None or c0_run["ba"] is None or c_run["aa"] is None or c0_run["aa"] is None:
        return None
    ratio = abs(c_run["ba"][0] - c0_run["ba"][0]) > BAND
    w, w0 = c_run["aa"][2] - c_run["aa"][1], c0_run["aa"][2] - c0_run["aa"][1]
    aa = not (1 - BAND <= c_run["aa"][0] <= 1 + BAND) or w > max(2 * w0, WIDTH_FLOOR)
    return ratio or aa


def score_lock(runs):
    """runs: {(cond, pass): {fig: row}}. Returns {cond: {"verdict":..., "moved": {fig: [pass flags]}}} for every cond other than c0."""
    out = {}
    conds = sorted({c for c, _p in runs} - {"c0"})
    passes = sorted({p for _c, p in runs})
    for c in conds:
        moved = {}
        for f in LOCK_FIGS:
            moved[f] = [lock_moved(runs.get((c, p), {}).get(f), runs.get(("c0", p), {}).get(f)) for p in passes]
        both = [f for f, fl in moved.items() if fl and all(x is True for x in fl)]
        anyf = [f for f, fl in moved.items() if any(x is True for x in fl)]
        unknown = [f for f, fl in moved.items() if any(x is None for x in fl)]
        verdict = "MOVES" if len(both) >= 2 else "TOLERATED" if not anyf and not unknown else "REPEAT"
        out[c] = {"verdict": verdict, "moved_in_all_passes": both, "moved_in_some_pass": anyf, "missing": unknown}
    return out


def read_csv(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def selftest():
    # bootstrap and outcomes on synthetic ratios
    lo, hi = boot_ci([1.0, 1.0, 1.0], 500)
    assert lo == hi == 1.0
    ten_ok = [1.00, 1.01, 0.99, 1.02, 0.98, 1.00, 1.01, 0.99, 1.00, 1.01]
    assert figure_outcome(ten_ok, 0.03, 500)[0] == "ACCEPT"
    assert figure_outcome(ten_ok[:5], 0.03, 500)[0] == "UNDECIDED"                  # no ACCEPT below 10 blocks
    assert figure_outcome([1.30, 1.31, 1.29], 0.03, 500)[0] == "UNDECIDED"          # a 1.3x effect needs 5 blocks: 3 are not a verdict
    assert figure_outcome([1.60, 1.61, 1.59], 0.03, 500)[0] == "UNDECIDED"
    assert figure_outcome([1.60, 1.61, 1.59, 1.60, 1.62], 0.03, 500)[0] == "REJECT"
    assert figure_outcome([2.1, 2.2, 2.0], 0.03, 500)[0] == "REJECT"                # >= 2x: 3 blocks are enough
    assert figure_outcome([1.30, 1.31, 1.29, 1.30, 1.30], 0.03, 500)[0] == "REJECT"
    assert figure_outcome([1.04, 1.05, 1.06, 1.05, 1.05, 1.04, 1.05, 1.06, 1.05, 1.05], 0.03, 500)[0] == "REJECT"   # small effect needs 10 blocks, has them
    assert figure_outcome([1.04, 1.05, 1.06], 0.03, 500)[0] == "UNDECIDED"          # a small effect at n=3 is not a verdict
    assert aa_clean([1.0, 1.01, 0.99], 0.03, 500) and not aa_clean([1.2, 1.21, 1.19], 0.03, 500)
    out = {f"f{i}": "ACCEPT" for i in range(10)}
    clean = {f: True for f in out}
    assert class_verdict(out, clean, ["f0"], 10) == "ACCEPTED"
    assert class_verdict(dict(out, f3="UNDECIDED"), clean, ["f0"], 10) == "ACCEPTED"             # 9 of 10 accept (90%)
    assert class_verdict(dict(out, f3="UNDECIDED", f4="UNDECIDED"), clean, ["f0"], 10) == "NOT-ACCEPTED"
    assert class_verdict(dict(out, f3="UNDECIDED", f4="UNDECIDED"), clean, ["f0"], 5) == "UNDECIDED"
    assert class_verdict(dict(out, f0="REJECT"), clean, ["f0"], 10) == "REJECTED"                # a headline REJECT
    assert class_verdict(dict(out, f5="REJECT"), clean, ["f0"], 10) == "NOT-ACCEPTED"             # one non-headline REJECT blocks ACCEPT, does not reject
    assert class_verdict(dict(out, f5="REJECT", f6="REJECT"), clean, ["f0"], 10) == "REJECTED"
    assert class_verdict(out, dict(clean, f1=False, f2=False), ["f0"], 10) == "INVALID"
    assert class_verdict(out, dict(clean, f0=False), ["f0"], 10) == "INVALID"
    assert class_verdict({}, {}, ["f0"], 10) == "NOT-RUN"
    # censored flags and run validity
    assert censored({"hop3f_censored": "True"}, "hop3f_p50_ms") and not censored({"hop3f_censored": "True"}, "hop2_p50_ms")
    assert valid_run({"rc": "0", "oom_killed": "False"}) and not valid_run({"rc": "1"}) and not valid_run({"rc": "0", "oom_killed": "True"})
    # the cells scorer on a synthetic table: 10 blocks, h6 equal to a0 (ACCEPT), l1 20% slower (REJECT of the headline)
    arms = {"a0": {"shape": "S12", "role": "ref"}, "a0z": {"shape": "S12", "role": "aa"}, "h6": {"shape": "S12", "role": "beside"},
            "p0": {"shape": "SP", "role": "ref"}, "p0z": {"shape": "SP", "role": "aa"}, "l1": {"shape": "SP", "role": "beside"}}
    ranges = {"classes": {"mid": {"headline": ["f"], "figures": {"f": {"role": "GATING", "margin": 0.03}, "g": {"role": "INFO", "margin": None}}}}}
    rnd = random.Random(3)
    rows = []
    for k in range(1, 11):
        for arm, base in (("a0", 100.0), ("a0z", 100.0), ("h6", 100.0), ("p0", 100.0), ("p0z", 100.0), ("l1", 120.0)):
            rows.append({"e2_class": "mid", "e2_arm": arm, "e2_block": str(k), "run_id": f"{arm}{k}", "rc": "0", "oom_killed": "False", "f": str(base * (1 + rnd.uniform(-0.005, 0.005)))})
    res = score_cells(rows, ranges, arms, 300)["mid"]
    assert res["h6"]["verdict"] == "ACCEPTED", res["h6"]
    assert res["l1"]["verdict"] == "REJECTED", res["l1"]
    assert res["shape_check_info"]["f"] == "SAME"
    # the lock scorer: c6 moves two figures in both passes
    def row(ba, aa):
        return {"ba": (ba, ba - 0.01, ba + 0.01), "aa": (aa, aa - 0.01, aa + 0.01)}
    runs = {}
    for p in ("p1", "p2"):
        runs[("c0", p)] = {f: row(0.90, 1.0) for f in LOCK_FIGS}
        runs[("c1", p)] = {f: row(0.90, 1.0) for f in LOCK_FIGS}
        runs[("c6", p)] = {f: row(0.90 if i >= 2 else 0.96, 1.0) for i, f in enumerate(LOCK_FIGS)}
        runs[("cio", p)] = {f: row(0.90 if i else 0.96, 1.0) for i, f in enumerate(LOCK_FIGS)}
    t = score_lock(runs)
    assert t["c1"]["verdict"] == "TOLERATED" and t["c6"]["verdict"] == "MOVES" and t["cio"]["verdict"] == "REPEAT", t
    # parse_scores on the kit's table format
    import os
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "ab-score.md")
        open(p, "w").write("## Verdicts\n\n| figure | role | PR | A | B | Z | B/A | pairs | A/A | verdict | note |\n|---|---|---|---|---|---|---|---|---|---|---|\n"
                           "| n_ctl_point | control | control | 17.8 | 17.7 | 17.8 | 0.992 [0.989, 0.995] | 20 | 0.998 [0.996, 1.001] | SAME |  |\n")
        r = parse_scores(p)["n_ctl_point"]
        assert r["ba"] == (0.992, 0.989, 0.995) and r["aa"] == (0.998, 0.996, 1.001)
    print("e2_score selftest ok")


def main(argv):
    if argv[:1] == ["--selftest"]:
        selftest()
        return 0
    if argv[:1] == ["cells"] and len(argv) >= 3:
        import importlib.util
        import os
        spec = importlib.util.spec_from_file_location("e2_plan", os.path.join(os.path.dirname(os.path.abspath(__file__)), "e2_plan.py"))
        plan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(plan)
        res = score_cells(read_csv(argv[1]), json.load(open(argv[2])), plan.ARMS)
        if "--json" in argv:
            json.dump(res, open(argv[argv.index("--json") + 1], "w"), indent=1, default=str)
        for cls, arms in res.items():
            for arm, d in arms.items():
                print(cls, arm, d.get("verdict", d))
        return 0
    if argv[:1] == ["lock"] and len(argv) >= 2:
        runs = {}
        for spec in argv[1:]:
            cond, p, path = spec.split(":", 2)
            runs[(cond, p)] = parse_scores(path)
        print(json.dumps(score_lock(runs), indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
